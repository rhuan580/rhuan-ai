from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from typing import Callable, Sequence

from translator import (
    DEFAULT_MODEL,
    DIRECTION_LABELS,
    VALID_DIRECTIONS,
    VALID_MODES,
    VALID_TONES,
    Direction,
    Mode,
    Tone,
    TranslationResult,
    TranslatorError,
    TranslatorService,
)


def _configure_stdio() -> None:
    """Garante codificação UTF-8 no terminal (especialmente no Windows)."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except OSError:
                pass


class Style:
    """Estilos ANSI leves com detecção automática de suporte no terminal."""

    def __init__(self, enabled: bool | None = None) -> None:
        if enabled is None:
            enabled = (
                hasattr(sys.stdout, "isatty")
                and sys.stdout.isatty()
                and "NO_COLOR" not in os.environ
            )
            if enabled and os.name == "nt":
                os.system("")  # Habilita sequências ANSI no console do Windows
        self.enabled = enabled

    def wrap(self, text: str, code: str) -> str:
        if not self.enabled:
            return text
        return f"\033[{code}m{text}\033[0m"

    def cyan(self, text: str) -> str:
        return self.wrap(text, "36")

    def green(self, text: str) -> str:
        return self.wrap(text, "32")

    def yellow(self, text: str) -> str:
        return self.wrap(text, "33")

    def red(self, text: str) -> str:
        return self.wrap(text, "31")

    def bold(self, text: str) -> str:
        return self.wrap(text, "1")

    def dim(self, text: str) -> str:
        return self.wrap(text, "2")


def copy_to_clipboard(text: str) -> bool:
    """Copia texto para a área de transferência do sistema operacional."""
    system = platform.system()
    try:
        if system == "Windows":
            subprocess.run(
                ["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value $input"],
                input=text,
                text=True,
                encoding="utf-8",
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True
        if system == "Darwin" and shutil.which("pbcopy"):
            subprocess.run(["pbcopy"], input=text, text=True, encoding="utf-8", check=True)
            return True
        for cmd in (["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"]):
            if shutil.which(cmd[0]):
                subprocess.run(cmd, input=text, text=True, encoding="utf-8", check=True)
                return True
    except (OSError, subprocess.SubprocessError):
        return False
    return False


def format_result(result: TranslationResult, style: Style) -> str:
    """Formata um TranslationResult para exibição legível no terminal."""
    header = style.cyan(f"[{result.pair_label} | {result.tone}]")
    lines = [f"{header} {style.green(result.translation)}"]

    if result.alternatives:
        lines.append(style.dim("  Alternativas:"))
        for alt in result.alternatives:
            lines.append(f"    • {alt}")

    if result.notes:
        lines.append(style.yellow(f"  Nota: {result.notes}"))

    return "\n".join(lines)


def format_help(style: Style) -> str:
    """Retorna o texto de ajuda com todos os comandos interativos."""
    return "\n".join(
        [
            style.bold("\nComandos disponíveis:"),
            "  /auto              Detecta automaticamente Inglês ↔ Português (padrão)",
            "  /en-pt  (ou /en)   Força tradução Inglês → Português (BR)",
            "  /pt-en  (ou /pt)   Força tradução Português → Inglês",
            "  /tom <opção>       Define o tom: natural, formal, informal, tecnico",
            "  /modo <opção>      Define o modo: direto (rápido) ou completo (alternativas + notas)",
            "  /completo          Atalho para /modo completo",
            "  /direto            Atalho para /modo direto",
            "  /explicar (/alt)   Mostra alternativas e notas da última tradução",
            "  /reverso  (/rev)   Traduz de volta a última tradução para conferir o sentido",
            "  /copiar            Copia a última tradução para a área de transferência",
            "  /multi             Inicia entrada de várias linhas (finalize com /fim ou 2 Enters)",
            "  /traduzir <texto>  Traduz texto mesmo se começar com '/'",
            "  /historico         Lista as traduções da sessão atual",
            "  /status            Exibe configurações atuais",
            "  /limpar            Limpa a tela do terminal",
            "  /ajuda             Mostra esta ajuda",
            "  /sair              Encerra o programa (também funciona Ctrl+C / Ctrl+D)",
            style.dim("\nDica: palavras como 'exit', 'quit' e 'sair' sem '/' são traduzidas normalmente!"),
        ]
    )


def read_multiline(
    input_fn: Callable[[str], str],
    output_fn: Callable[[str], None],
    style: Style,
) -> str:
    """Lê múltiplas linhas até '/fim', duas linhas vazias seguidas ou EOF."""
    output_fn(
        style.dim(
            "Modo multilinha: cole/digite o texto. Envie '/fim' ou pressione Enter duas vezes para traduzir:"
        )
    )
    lines: list[str] = []
    empty_streak = 0
    while True:
        try:
            line = input_fn("... ")
        except EOFError:
            break
        if line.strip().lower() == "/fim":
            break
        if line == "":
            if not lines:
                continue
            empty_streak += 1
            if empty_streak >= 2:
                break
            lines.append("")
        else:
            empty_streak = 0
            lines.append(line)
    return "\n".join(lines).strip()


def _translate_and_print(
    service: TranslatorService,
    text: str,
    output_fn: Callable[[str], None],
    style: Style,
    *,
    is_tty: bool = False,
) -> None:
    if is_tty:
        sys.stdout.write(style.dim("Traduzindo..."))
        sys.stdout.flush()
    try:
        result = service.translate(text)
    except TranslatorError as exc:
        if is_tty:
            sys.stdout.write("\r\033[K")
            sys.stdout.flush()
        output_fn(style.red(f"Erro: {exc}"))
        return

    if is_tty:
        sys.stdout.write("\r\033[K")
        sys.stdout.flush()
    output_fn(format_result(result, style))


def handle_command(
    raw_input: str,
    service: TranslatorService,
    *,
    input_fn: Callable[[str], str],
    output_fn: Callable[[str], None],
    clipboard_fn: Callable[[str], bool],
    style: Style,
    is_tty: bool = False,
) -> bool:
    """Processa um comando '/...' ou texto normal. Retorna False para encerrar."""
    stripped = raw_input.strip()
    if not stripped:
        return True

    if not stripped.startswith("/"):
        _translate_and_print(service, stripped, output_fn, style, is_tty=is_tty)
        return True

    parts = stripped.split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    if cmd in ("/sair", "/exit", "/quit", "/q"):
        output_fn(style.cyan("Encerrando o Tradutor-AI. Até logo!"))
        return False

    if cmd in ("/ajuda", "/help", "/?"):
        output_fn(format_help(style))
        return True

    if cmd == "/auto":
        service.direction = "auto"
        output_fn(style.cyan(f"Direção definida: {DIRECTION_LABELS['auto']}"))
        return True

    if cmd in ("/en-pt", "/en"):
        service.direction = "en-pt"
        output_fn(style.cyan(f"Direção definida: {DIRECTION_LABELS['en-pt']}"))
        return True

    if cmd in ("/pt-en", "/pt"):
        service.direction = "pt-en"
        output_fn(style.cyan(f"Direção definida: {DIRECTION_LABELS['pt-en']}"))
        return True

    if cmd == "/tom":
        if not arg:
            output_fn(f"Tom atual: {service.tone}. Opções: {', '.join(VALID_TONES)}")
            return True
        chosen = arg.lower()
        if chosen not in VALID_TONES:
            output_fn(style.yellow(f"Tom inválido '{arg}'. Use: {', '.join(VALID_TONES)}"))
            return True
        service.tone = chosen  # type: ignore[assignment]
        output_fn(style.cyan(f"Tom definido: {service.tone}"))
        return True

    if cmd == "/modo":
        if not arg:
            output_fn(f"Modo atual: {service.mode}. Opções: {', '.join(VALID_MODES)}")
            return True
        chosen = arg.lower()
        if chosen not in VALID_MODES:
            output_fn(style.yellow(f"Modo inválido '{arg}'. Use: {', '.join(VALID_MODES)}"))
            return True
        service.mode = chosen  # type: ignore[assignment]
        output_fn(style.cyan(f"Modo definido: {service.mode}"))
        return True

    if cmd in ("/completo", "/direto"):
        service.mode = cmd[1:]  # type: ignore[assignment]
        output_fn(style.cyan(f"Modo definido: {service.mode}"))
        return True

    if cmd in ("/explicar", "/alt", "/detalhes"):
        try:
            explained = service.explain_last()
        except TranslatorError as exc:
            output_fn(style.yellow(str(exc)))
            return True
        output_fn(format_result(explained, style))
        return True

    if cmd in ("/reverso", "/rev"):
        try:
            reversed_res = service.reverse_last()
        except TranslatorError as exc:
            output_fn(style.yellow(str(exc)))
            return True
        output_fn(f"{style.dim('[Tradução reversa]')} {format_result(reversed_res, style)}")
        return True

    if cmd in ("/copiar", "/copy"):
        last = service.last_result
        if last is None:
            output_fn(style.yellow("Nenhuma tradução disponível para copiar."))
            return True
        if clipboard_fn(last.translation):
            output_fn(style.green("Última tradução copiada para a área de transferência!"))
        else:
            output_fn(style.yellow("Não foi possível acessar a área de transferência neste ambiente."))
        return True

    if cmd == "/multi":
        multiline_text = read_multiline(input_fn, output_fn, style)
        if not multiline_text:
            output_fn(style.dim("Entrada multilinha vazia; nada foi enviado."))
            return True
        _translate_and_print(service, multiline_text, output_fn, style, is_tty=is_tty)
        return True

    if cmd == "/traduzir":
        if not arg:
            output_fn(style.yellow("Uso: /traduzir <texto>"))
            return True
        _translate_and_print(service, arg, output_fn, style, is_tty=is_tty)
        return True

    if cmd in ("/historico", "/hist"):
        if not service.history:
            output_fn(style.dim("Histórico vazio nesta sessão."))
            return True
        output_fn(style.bold(f"\nHistórico da sessão ({len(service.history)}):"))
        for idx, item in enumerate(service.history, start=1):
            src_preview = item.source_text.replace("\n", " ")[:45]
            dst_preview = item.translation.replace("\n", " ")[:55]
            output_fn(f"  {idx}. [{item.pair_label}] {src_preview} -> {dst_preview}")
        return True

    if cmd == "/status":
        output_fn(
            "\n".join(
                [
                    style.bold("\nStatus da sessão:"),
                    f"  Modelo:    {service.model}",
                    f"  Direção:   {DIRECTION_LABELS[service.direction]} ({service.direction})",
                    f"  Tom:       {service.tone}",
                    f"  Modo:      {service.mode}",
                    f"  Traduções: {len(service.history)}",
                ]
            )
        )
        return True

    if cmd in ("/limpar", "/cls", "/clear"):
        os.system("cls" if os.name == "nt" else "clear")
        return True

    output_fn(style.yellow(f"Comando desconhecido: '{cmd}'. Digite /ajuda para ver os comandos."))
    return True


def run_interactive(
    service: TranslatorService,
    *,
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
    clipboard_fn: Callable[[str], bool] = copy_to_clipboard,
    style: Style | None = None,
) -> None:
    """Executa o loop interativo no terminal."""
    active_style = style or Style()
    is_tty = active_style.enabled

    output_fn(active_style.bold("=== Tradutor-AI (EN ↔ PT-BR) ==="))
    output_fn(
        active_style.dim(
            f"Modelo: {service.model} | Digite /ajuda para comandos, /multi para colar parágrafos, /sair para encerrar."
        )
    )

    while True:
        prompt = f"\n[{service.direction} | {service.tone} | {service.mode}] > "
        try:
            user_input = input_fn(prompt)
        except (KeyboardInterrupt, EOFError):
            output_fn("")
            output_fn(active_style.cyan("Encerrando o Tradutor-AI. Até logo!"))
            break

        should_continue = handle_command(
            user_input,
            service,
            input_fn=input_fn,
            output_fn=output_fn,
            clipboard_fn=clipboard_fn,
            style=active_style,
            is_tty=is_tty,
        )
        if not should_continue:
            break


def build_arg_parser() -> argparse.ArgumentParser:
    """Configura argumentos de linha de comando para uso direto ou interativo."""
    parser = argparse.ArgumentParser(
        prog="rhuan-ai",
        description="Tradutor-AI bidirecional Inglês ↔ Português (Brasil) com Google Gemini.",
    )
    parser.add_argument(
        "text",
        nargs="*",
        help="Texto para tradução rápida (se omitido, inicia o modo interativo ou lê da entrada padrão).",
    )
    parser.add_argument(
        "--dir",
        choices=VALID_DIRECTIONS,
        default="auto",
        help="Direção da tradução (padrão: auto).",
    )
    parser.add_argument(
        "--tom",
        choices=VALID_TONES,
        default="natural",
        help="Tom/registro da tradução (padrão: natural).",
    )
    parser.add_argument(
        "--modo",
        choices=VALID_MODES,
        default="direto",
        help="Modo de saída (padrão: direto).",
    )
    parser.add_argument(
        "--modelo",
        default=None,
        help=f"Modelo Gemini a usar (padrão: GEMINI_MODEL ou {DEFAULT_MODEL}).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Imprime o resultado em JSON no modo direto/pipe.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    _configure_stdio()
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    style = Style()

    try:
        service = TranslatorService.from_env(
            model=args.modelo,
            direction=args.dir,
            tone=args.tom,
            mode=args.modo,
        )
    except TranslatorError as exc:
        print(style.red(f"Erro de configuração: {exc}"), file=sys.stderr)
        return 1

    direct_text = " ".join(args.text).strip()
    if not direct_text and not sys.stdin.isatty():
        direct_text = sys.stdin.read().strip()

    if direct_text:
        try:
            result = service.translate(direct_text)
        except TranslatorError as exc:
            print(style.red(f"Erro: {exc}"), file=sys.stderr)
            return 1

        if args.json:
            payload = {
                "source_language": result.source_language,
                "target_language": result.target_language,
                "translation": result.translation,
                "alternatives": result.alternatives,
                "notes": result.notes,
                "tone": result.tone,
                "mode": result.mode,
            }
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(format_result(result, style))
        return 0

    run_interactive(service, style=style)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

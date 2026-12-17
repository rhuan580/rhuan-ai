# rhuan-ai (Tradutor-AI EN ↔ PT-BR)

Tradutor interativo de linha de comando entre **Inglês** e **Português (Brasil)** usando o SDK oficial **`google-genai`**.

## Configuração

1. Crie e ative um ambiente virtual (ou utilize o `venv` existente):
   ```powershell
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. Copie `.env.example` para `.env` e adicione sua chave da API do Google AI Studio:
   ```env
   GEMINI_API_KEY=sua_chave_aqui
   # GEMINI_MODEL=gemini-3.8-flash
   ```

## Uso

### Modo interativo
```powershell
python main.py
```

Comandos disponíveis na sessão:
- `/auto`, `/en-pt` (`/en`), `/pt-en` (`/pt`): alterna detecção automática ou fixa a direção.
- `/tom <natural|formal|informal|tecnico>`: ajusta o estilo da tradução.
- `/modo <direto|completo>` (ou `/direto`, `/completo`): alterna entre resposta direta e resposta com alternativas + notas.
- `/explicar` (`/alt`): mostra alternativas e nuances da última tradução sem precisar redigitar.
- `/reverso` (`/rev`): traduz de volta a última tradução para validar o sentido.
- `/copiar`: copia a última tradução para a área de transferência.
- `/multi`: permite colar/digitar textos com várias linhas/parágrafos (finalize com `/fim` ou 2 Enters).
- `/traduzir <texto>`: traduz textos que comecem com `/`.
- `/historico`, `/status`, `/limpar`, `/ajuda`, `/sair`.

> Palavras como `exit`, `quit` e `sair` sem `/` são traduzidas normalmente!

### Modo direto (argumentos ou pipe)
```powershell
python main.py "How are you doing?"
python main.py --dir pt-en --tom formal "Agradeço pelo retorno rápido."
echo "Bom dia!" | python main.py --modo completo --json
```

## Testes
```powershell
python -m unittest discover -s tests -v
```

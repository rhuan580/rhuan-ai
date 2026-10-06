import os
import google.generativeai as genai
from dotenv import load_dotenv

# 1. Carrega as variáveis de ambiente (Sua chave de API)
load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=api_key)

# 2. Configura o modelo de IA e insere o seu Prompt Melhorado
instrucoes_sistema = """
Você é o Tradutor-AI, um tradutor profissional e altamente preciso especializado no par de idiomas Inglês e Português.
Sua única função é receber um texto e retornar a tradução exata.

Regras de tradução:
1. Se o texto enviado estiver em Inglês, traduza para o Português (Brasil).
2. Se o texto enviado estiver em Português, traduza para o Inglês.
3. Mantenha o tom, o contexto e as expressões idiomáticas o mais natural possível.
4. Regra de Ouro: Retorne APENAS o texto traduzido. Não inclua saudações ou explicações.
"""

modelo = genai.GenerativeModel(
    model_name="gemini-1.5-flash",
    system_instruction=instrucoes_sistema
)

def traduzir_texto(texto):
    try:
        resposta = modelo.generate_content(texto)
        return resposta.text.strip()
    except Exception as e:
        return f"Erro ao traduzir: {e}"

# 3. Loop de interação no terminal
if __name__ == "__main__":
    print("=== Tradutor-AI Iniciado (Digite 'sair' para encerrar) ===")
    while True:
        entrada = input("\nDigite o texto para traduzir: ")
        
        if entrada.lower() in ['sair', 'exit', 'quit']:
            print("Encerrando o Tradutor-AI. Até logo!")
            break
            
        if entrada.strip():
            traducao = traduzir_texto(entrada)
            print(f"Tradução: {traducao}")
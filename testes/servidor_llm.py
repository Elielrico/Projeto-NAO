from flask import Flask, jsonify, request
import requests
import ollama
from pathlib import Path #biblioteca para manipular arquivo de preferencias
import json

from config import ACOES, JSON_SCHEMA

app = Flask(__name__)

#url que envia o texto de fala para o servidor de comando do NAO
url = "http://127.0.0.1:5000/falar"

# Carrega o System Prompt
CAMINHO_PROMPT = Path("system_prompt_nao_PRICE.md")

#Lê o arquivo do system prompt
SYSTEM_PROMPT = CAMINHO_PROMPT.read_text(encoding="utf-8")

#Ativa o histórico
historico = [
        {'role': 'system','content': SYSTEM_PROMPT}
    ]

#Recebe o caminho do arquivo
ARQUIVO_PREFERENCIAS = Path("preferencias.md")

#função para ler as preferências do arquivo preferencias.md
def carregar_preferencias():
    #Verifica se o arquivo existe - caso não exista ele cria um e adicona uma linha "# Preferências da criança"
    if not ARQUIVO_PREFERENCIAS.exists():
        ARQUIVO_PREFERENCIAS.write_text(
            "# Preferências da criança\n",
            encoding="utf-8"
        )
    #Faz a leitura do arquivo
    linhas = ARQUIVO_PREFERENCIAS.read_text(
            encoding="utf-8"
        ).splitlines() #separa a string em uma lista - separando pelas quebras de linha

    #Cria um conjunto vazio
    preferencias = set()

    #Percorrendo as linhas do arquvo
    for linha in linhas:
        item = linha.strip() #remover espaços em branco (.strip)

        if item.startswith("-"): #remover marcador markdown - verficia se a string começa com "-"
            item = item[1:].strip() #remove o primeiro caracter da string

        if item and not item.startswith("#"): #verifica se item não está vazio e se a linha não começa com #
            preferencias.add(item.lower()) #adiciona a preferência ao conjunto em letras minusculas (item.lower)

    return preferencias

#Função para salvar as novas preferências
def salvar_preferencia(nova_preferencia):

    nova_preferencia = nova_preferencia.strip().lower #formata a string removendo os espaços em branco e deixando em minúsculo

    if not nova_preferencia: #verifica se a nova prefrencia existe/não é vazia
        return False

    preferencias = carregar_preferencias() #a variável preferencias recebe o conjunto das preferências já cadastradas

    #Verifica se a nova_preferencia já exise no conjunto preferencias
    if nova_preferencia in preferencias:
        return False #evita duplicações

    #Abre o arquivo para edição
    with ARQUIVO_PREFERENCIAS.open(
        "a",
        encoding="utf-8"
    ) as arquivo:

        arquivo.write(f"- {nova_preferencia}\n") #Salva a nova preferência no arquivo

    print(f"[MEMÓRIA] Nova preferência: {nova_preferencia}")

    return True

# Carrega preferências diretamente do arquivo
preferencias = carregar_preferencias()

entrada = f"""

Preferências já conhecidas:
{json.dumps(sorted(preferencias), ensure_ascii=False)}

Ações disponíveis:
{json.dumps(ACOES, ensure_ascii=False)}

Gere a próxima interação seguindo o System Prompt.
"""

#Rota que é chamada pelo servidor de comando do NAO, trazendo o comando de fala do usuário
@app.route('/modo_ia', methods=['POST'])
def executar_llama():
    #return jsonify({"status": "iniciado"})
    #Recebe o texto convertido do audio
    data = request.json

    if not data or 'palavra' not in data:
        return jsonify({
            "status": "erro",
            "mensagem": "Campo 'palavra' não foi enviado."
        }), 400

    entrada_usuario = data['palavra']

    print("Entrada: {}\n".format(entrada_usuario))

    if entrada_usuario != "":
        print("Recebeeeeeeeuuuuu")

        # **************** Adiciona a mensagem do usuário ao histórico ****************
        historico.append({'role': 'user', 'content': entrada_usuario})
        try:
            # Envia todo o histórico atualizado para o Ollama
            response = ollama.chat(
                model='robo_nao',  # Ou 'llama3.2'
                messages=mensagens,
                format=JSON_SCHEMA,
                options={
                    "temperature": 0.2, #define a taxa de criatividade
                    "num_predict": 120
                },
                stream=False
            )

            # Interpreta JSON
            resultado = json.loads(response.message.content)

            # Validação dos campos - verifica se a LLM gerou a saída corretamente no formato desejado
            if set(resultado.keys()) != {
                "new_preference",
                "nao_action",
                "speech"
                }:
                raise ValueError("Estrutura JSON inválida")

            # Validação da ação - Verifica se a ação escolhida existe na lista de ações
            if resultado["nao_action"] not in ACOES:
                resultado["nao_action"] = None

            # Salva automaticamente a nova preferência
            if resultado["new_preference"] is not None:

                salvou = salvar_preferencia(
                resultado["new_preference"]
                )

            if not salvou:
                resultado["new_preference"] = None
                         
            # Exibe a resposta na tela
            print(f"Robô NAO: {resultado}\n")
                    
            # Salva a resposta do robô no histórico para dar sequência à conversa
            historico.append({"role": "assistant","content": json.dumps(resultado, ensure_ascii=False)})

            try:
                #Retorna a resposta ao servidor de controle do NAO via JSON
                requests.post(url,json={resultado} ,timeout=2.0)
            except Exception as e:
                print("Erro ao chamar rota!!!!! {}\n".format(e))

            #return jsonify({"resposta": resposta_robo})
        
        except Exception as e:
            print(f"Erro ao se comunicar com o Ollama: {e}\n")
        return jsonify({resultado})
    else:
        print("Nãoooooooooooooo recebeu")
        try:
            requests.post(url,json={"resposta": "vazio"} ,timeout=2.0)
        except Exception as e:
            print("Erro ao chamar rota!!!!! {}\n".format(e))
        return jsonify({
            "status": "ok",
            "resposta": "vazio"
        })
    

if __name__ == '__main__':
    # Executa a lógica antes de iniciar o servidor

    app.run(host='0.0.0.0', port=5001, debug=False)
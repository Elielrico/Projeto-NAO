# -*- coding: utf-8 -*-
from flask import Flask, jsonify, Response, request
from naoqi import ALProxy
import threading
import requests
import time
import importlib #para importar movimentos

app = Flask(__name__)

IP = "127.0.0.1"
PORT = 62027

#Inicializando serviçõs do NAO
memory = ALProxy("ALMemory", IP, PORT)
motion = ALProxy("ALMotion", IP, PORT)
tts = ALProxy("ALTextToSpeech", IP, PORT)
asr = ALProxy("ALSpeechRecognition", IP, PORT)
#asr.unsubscribe("MeuReconhecedor")
tts.setVolume(0.6)

vocabulario = [
    "oi",
    "ola",
    "dançar",
    "parar",
    "beijos",
    "sair",
    "sim",
    "não"
]

def preparar_asr():
    print("Verificando estado do ASR...")
    try:
        asr.unsubscribe("MeuReconhecedor")
        print("ASR estava ativo. Foi desativado.")

    except Exception as e:
        print("ASR já estava desativado.")

    asr.setVocabulary(vocabulario, False)

    asr.subscribe("MeuReconhecedor")

    print("ASR preparado e ativado.")

def iniciar_servico():
    print("NAO está ouvindo...")

    try:
        while True:

            resultado = memory.getData("WordRecognized")

            if resultado:
                print("Reconhecido:", resultado)
                s = resultado[0]

                if s.lower() in ['sair', 'exit', 'quit']:
                    print("Robô NAO: Tchau! Até a próxima.")
                    asr.unsubscribe("MeuReconhecedor")
                    break
                rota = "http://127.0.0.1:5001/modo_ia"
                try:
                    requests.post(rota,json={"palavra": s} ,timeout=30.0)
                except Exception as e:
                    print("Erro ao chmar rota!!!!! {}\n".format(e))
            
            memory.insertData("WordRecognized", "") #limpa a memoria

        time.sleep(0.1)

    except KeyboardInterrupt:
        asr.unsubscribe("MeuReconhecedor")

# Dicionário global que armazenará as funções de movimento
ACOES = {}
PASTA_MOVIMENTOS = "../movimentos"

#função que carrega os movimentos salvos na pasta "movimentos"
def carregar_movimentos():
    #Escaneia a pasta 'movimentos' e importa todas as funções automaticamente
    print("\n--- Carregando Movimentos ---")
    
    # Garante que a pasta existe
    if not os.path.exists(PASTA_MOVIMENTOS):
        os.makedirs(PASTA_MOVIMENTOS)
        return

    for arquivo in os.listdir(PASTA_MOVIMENTOS):
        if arquivo.endswith(".py") and arquivo != "__init__.py":
            nome_modulo = arquivo[:-3]  # Remove o '.py'
            
            try:
                modulo = importlib.import_module(PASTA_MOVIMENTOS + "." + nome_modulo)
                
                for nome_funcao in dir(modulo):
                    funcao = getattr(modulo, nome_funcao)
                    
                    # Verifica se é uma função e se o nome bate (independente de maiúsculas)
                    if callable(funcao) and nome_funcao.lower() == nome_modulo.lower():
                        # SALVAMOS SEMPRE EM MINÚSCULO PARA NÃO TER ERRO NA URL
                        chave_da_url = nome_modulo.lower() 
                        ACOES[chave_da_url] = funcao
                        print("Sucesso: Comando pronto em -> /executar/{}".format(chave_da_url))
            except Exception as e:
                print("Erro ao carregar modulo {}: {}".format(nome_modulo, e))
    print("-----------------------------\n")

#Função que exeuta a ação do robô
def api_reacao(nome_reacao):
    global motion
    if nome_reacao not in ACOES:
        return jsonify({"status": "erro", "mensagem": "Reacao nao encontrada"}), 404

    try:
        # 1. Busca os dados do arquivo .py (names, times, keys, label)
        names, times, keys, label = ACOES[nome_reacao]()
        
        if motion:
            # 2. Ativa os motores (Stiffness)
            motion.stiffnessInterpolation("Body", 1.0, 1.0)

            # 3. Executa a interpolação
            # Ordem do NAOqi: nomes, chaves (ângulos), tempos
            motion.angleInterpolation(names, keys, times, True)

            return jsonify({"status": "sucesso", "acao": label})

    except Exception as e:
        print("Erro no Robo: " + str(e))
        return jsonify({"status": "erro", "mensagem": str(e)}), 500

#rota de destino da chamada da llm
@app.route('/falar', methods=['POST'])
def falar():
    global tts
    try:
        data = request.get_json()

        if not data:
            return jsonify({
                "status": "erro",
                "mensagem": "JSON não recebido"
            }), 400

        resposta_nao = data.get("resposta", "")

        resposta_nao = data["speech"]
        acao = data["nao_action"]

        print("\nEle entrou pra falar")
        print("Resposta:", resposta_nao)

        if resposta_nao == "":
            return jsonify({
                "status": "erro",
                "mensagem": "Resposta vazia"
            }), 400

        if resposta_nao == "vazio":
            tts.say("Nao consigo ler nada")

        else:
            # Converte Unicode para UTF-8
            if isinstance(resposta_nao, unicode):
                resposta_nao = resposta_nao.encode('utf-8')

            tts.say(resposta_nao)
            api_reacao(acao)

        return jsonify({
            "status": "ok",
            "resposta": "fala executada"
        })

    except Exception as e:
        print("Erro de execução de fala: {}".format(e))

        return jsonify({
            "status": "erro",
            "mensagem": str(e)
        }), 500

if __name__ == '__main__':
    preparar_asr()
    # Inicia a thread de confirmação de inicialização (START)
    thread = threading.Thread(target=iniciar_servico)
    thread.daemon = True
    thread.start()
    app.run(host='0.0.0.0', port=5000, debug=False)
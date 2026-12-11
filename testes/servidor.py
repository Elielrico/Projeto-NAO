# -*- coding: utf-8 -*-
from flask import Flask, jsonify, Response, request
from naoqi import ALProxy
import threading
import requests
import time
import importlib #para importar movimentos
import os
import sys
import importlib
from pathlib import Path

app = Flask(__name__)

IP = "169.254.65.171"
PORT = 9559

#from stream import stream_nao_frames

#Inicializando serviçõs do NAO
memory = ALProxy("ALMemory", IP, PORT)
motion = ALProxy("ALMotion", IP, PORT)
tts = ALProxy("ALTextToSpeech", IP, PORT)
asr = ALProxy("ALSpeechRecognition", IP, PORT)
posture = ALProxy("ALRobotPosture", IP, PORT)
#Ativando posição inicial (em pé)
posture.goToPosture("StandInit", 0.2)
tts.setVolume(0.6)

vocabulario = [
    "oi",
    "ola",
    "dançar",
    "parar",
    "beijos",
    "sair",
    "sim",
    "não",
    "tudo bem",
    "bem",
    "legal",
    "bom",
    "gostei",
    "não gostei",
    "ruim",
    "mais ou menos",
    "tchau",
    "nada",
    "me ajude"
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
    global motion
    print("NAO está ouvindo...")

    try:
        while True:

            resultado = memory.getData("WordRecognized")

            if resultado:
                print("Reconhecido:", resultado)
                s = resultado[0]

                if s.lower() in ['sair', 'exit', 'quit', 'tchau']:
                    print("Robô NAO: Tchau! Até a próxima.")
                    tts.say("tchau ate mais")
                    asr.unsubscribe("MeuReconhecedor")
                    motion.rest()
                    break
                rota = "http://127.0.0.1:5001/modo_ia"
                try:
                    requests.post(rota,json={"palavra": s} ,timeout=25.0) #ficar de olho nesse timeout
                except Exception as e:
                    print("Erro ao chmar rota!!!!! {}\n".format(e))
            
            memory.insertData("WordRecognized", "") #limpa a memoria

            time.sleep(0.1)

    finally:
        asr.unsubscribe("MeuReconhecedor")
        print("Serviço de reconhecimento encerrado.")

# Dicionário global que armazenará as funções de movimento
ACOES = {}
# Caminho absoluto baseado na localização deste arquivo
PASTA_MOVIMENTOS = Path(__file__).resolve().parent.parent / "movimentos"

# Adiciona a pasta projeto ao caminho de busca do Python
PASTA_PROJETO = PASTA_MOVIMENTOS.parent

if str(PASTA_PROJETO) not in sys.path:
    sys.path.insert(0, str(PASTA_PROJETO))


def carregar_movimentos():

    print("\n--- Carregando Movimentos ---")

    if not PASTA_MOVIMENTOS.exists():
        print("Pasta de movimentos não encontrada!")
        return

    for arquivo in PASTA_MOVIMENTOS.glob("*.py"):

        if arquivo.name == "__init__.py":
            continue

        nome_modulo = arquivo.stem

        try:
            modulo = importlib.import_module(
                "movimentos." + nome_modulo
            )

            for nome_funcao in dir(modulo):

                funcao = getattr(modulo, nome_funcao)

                if (
                    callable(funcao)
                    and nome_funcao.lower() == nome_modulo.lower()
                ):

                    chave_da_url = nome_modulo.lower()

                    ACOES[chave_da_url] = funcao

                    print(
                        "Sucesso: Comando pronto em -> /executar/{}".format(
                            chave_da_url
                        )
                    )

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

def executar_fala(texto):
    try:
        print("Iniciando fala...")
        tts.say(texto)
        print("Fala finalizada!")

    except Exception as e:
        print("Erro na execução da fala: {}".format(e))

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
            asr.unsubscribe("MeuReconhecedor")
            tts.say("Nao consigo ler nada")
            asr.subscribe("MeuReconhecedor")

        else:
            """
            # Converte Unicode para UTF-8
            if isinstance(resposta_nao, unicode):
                resposta_nao = resposta_nao.encode('utf-8')
            #desabilita o reconhecimento de fala pro robô não identificar a própria voz
            asr.unsubscribe("MeuReconhecedor")
            tts.say(resposta_nao)
            api_reacao(acao)
            asr.subscribe("MeuReconhecedor")
            """
            # Converte Unicode para UTF-8
            if isinstance(resposta_nao, unicode):
                resposta_nao = resposta_nao.encode('utf-8')

            # Desabilita o reconhecimento para evitar reconhecer a própria voz
            asr.unsubscribe("MeuReconhecedor")

            try:
                # Cria uma thread para executar a fala
                thread_fala = threading.Thread(
                target=executar_fala,
                args=(resposta_nao,)
                )

                # Inicia a fala em paralelo
                thread_fala.start()

                # Executa o movimento enquanto o NAO fala
                resultado_acao = api_reacao(acao)

                # Aguarda a fala terminar
                thread_fala.join()

            finally:
                # Reativa o reconhecimento após fala e movimento
                asr.subscribe("MeuReconhecedor")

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
    carregar_movimentos()
    # Inicia a thread de confirmação de inicialização (START)
    thread = threading.Thread(target=iniciar_servico)
    thread.daemon = True
    thread.start()
    # Inicia a thread de captura de frames do NAO
    #thread_frame = threading.Thread(target=stream_nao_frames)
    #thread_frame.daemon = True
    #thread_frame.start()
    app.run(host='0.0.0.0', port=5000, debug=False)
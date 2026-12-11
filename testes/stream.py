def stream_nao_frames():
    global IP, PORT
    videoProxy = ALProxy("ALVideoDevice", IP, PORT)
    resolution = vision_definitions.kQVGA # 320x240
    colorSpace = vision_definitions.kRGBColorSpace
    
    client = videoProxy.subscribe("python_client", resolution, colorSpace, 5)
    
    try:
        while True:
            naoImage = videoProxy.getImageRemote(client)
            if naoImage is None:
                continue

            width = naoImage[0]
            height = naoImage[1]
            image_data = naoImage[6]

            url = "http://127.0.0.1:5001/frame"

            # Codificar imagem em base64
            img_base64 = base64.b64encode(image_data).decode('utf-8')

            # Enviar para o servidor Flask --> Python 3
            try:
                requests.post(url,
                    json={
                        "width": width,
                        "height": height,
                        "image": img_base64,
                        "status": 1
                    },
                    timeout=2.0 # Timeout curto para não acumular atraso
                )
                
            except Exception as e:
                print("Erro ao postar frame: {}".format(e))
            #pausa para enviar aproximadamente 14 frames por segundo
            time.sleep(0.07)
                
    finally:
        videoProxy.unsubscribe(client)
        print("Câmera desligada")
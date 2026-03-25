import socket
import threading
import json
import sys
import time
import uuid

HOST = "127.0.0.1"


class NodoP2P:
    def __init__(self, nombre, puerto, peers):
        self.nombre = nombre
        self.puerto = puerto
        self.peers = peers  # lista de puertos de otros nodos
        self.activo = True

        # Para controlar duplicados:
        # guardamos versiones del rumor ya vistas
        self.vistos = set()

        # Para que no salgan varios prompts a la vez
        self.lock_input = threading.Lock()

    def iniciar_servidor(self):
        servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        servidor.bind((HOST, self.puerto))
        servidor.listen()

        print(f"[{self.nombre}] Escuchando en {HOST}:{self.puerto}")

        while self.activo:
            try:
                conn, addr = servidor.accept()
                hilo = threading.Thread(target=self.manejar_conexion, args=(conn, addr), daemon=True)
                hilo.start()
            except Exception as e:
                if self.activo:
                    print(f"[{self.nombre}] Error aceptando conexión: {e}")

    def manejar_conexion(self, conn, addr):
        try:
            data = conn.recv(65536).decode()
            if not data:
                return

            mensaje = json.loads(data)

            if mensaje["tipo"] == "STOP":
                print(f"\n[{self.nombre}] Se recibió 'BASTA'. Fin del cotilleo.")
                self.activo = False
                self.reenviar_stop(mensaje)
                return

            if mensaje["tipo"] == "RUMOR":
                self.procesar_rumor(mensaje)

        except Exception as e:
            if self.activo:
                print(f"[{self.nombre}] Error manejando conexión: {e}")
        finally:
            conn.close()

    def firma_rumor(self, rumor_lista):
        # Convertimos la cadena de cotilleos en una firma única
        return " | ".join(rumor_lista)

    def procesar_rumor(self, mensaje):
        rumor = mensaje["rumor"]
        firma = self.firma_rumor(rumor)

        if firma in self.vistos:
            return

        self.vistos.add(firma)

        print(f"\n[{self.nombre}] Rumor recibido:")
        for i, parte in enumerate(rumor, start=1):
            print(f"   {i}. {parte}")

        # Para evitar que varios hilos pidan input a la vez
        with self.lock_input:
            if not self.activo:
                return

            respuesta = input(
                f"\n[{self.nombre}] Escribe un nuevo cotilleo para añadir "
                f"(o escribe 'basta' para parar): "
            ).strip()

            if respuesta.lower() == "basta":
                stop_msg = {
                    "tipo": "STOP",
                    "id": str(uuid.uuid4()),
                    "origen": self.nombre
                }
                self.activo = False
                self.reenviar_stop(stop_msg)
                print(f"[{self.nombre}] Has dicho BASTA. Fin del cotilleo.")
                return

            if not respuesta:
                respuesta = f"{self.nombre} no quiso añadir nada interesante"

            nuevo_rumor = rumor + [f"{self.nombre}: {respuesta}"]

            print(f"\n[{self.nombre}] Nuevo rumor generado:")
            for i, parte in enumerate(nuevo_rumor, start=1):
                print(f"   {i}. {parte}")

            nuevo_mensaje = {
                "tipo": "RUMOR",
                "id": str(uuid.uuid4()),
                "origen": self.nombre,
                "rumor": nuevo_rumor
            }

            # Marcamos también esta nueva versión como vista
            nueva_firma = self.firma_rumor(nuevo_rumor)
            self.vistos.add(nueva_firma)

            self.broadcast(nuevo_mensaje)

    def enviar_a_peer(self, peer_port, mensaje):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(2)
                s.connect((HOST, peer_port))
                s.sendall(json.dumps(mensaje).encode())
        except Exception:
            # Si un nodo no está levantado todavía, no pasa nada
            pass

    def broadcast(self, mensaje):
        for peer in self.peers:
            self.enviar_a_peer(peer, mensaje)

    def reenviar_stop(self, mensaje):
        for peer in self.peers:
            self.enviar_a_peer(peer, mensaje)

    def lanzar_rumor_inicial(self):
        texto = input(f"[{self.nombre}] Escribe el rumor inicial: ").strip()
        if not texto:
            texto = "Dicen que hoy va a pasar algo increíble..."

        rumor_inicial = [f"{self.nombre}: {texto}"]

        mensaje = {
            "tipo": "RUMOR",
            "id": str(uuid.uuid4()),
            "origen": self.nombre,
            "rumor": rumor_inicial
        }

        self.vistos.add(self.firma_rumor(rumor_inicial))

        print(f"\n[{self.nombre}] Lanzando rumor inicial...")
        self.broadcast(mensaje)


def main():
    """
    Uso:
    python nodo.py NOMBRE PUERTO PEER1 PEER2 ... [--start]

    Ejemplo:
    python nodo.py Ana 5000 5001 5002 --start
    python nodo.py Luis 5001 5000 5002
    python nodo.py Marta 5002 5000 5001
    """
    if len(sys.argv) < 4:
        print("Uso: python nodo.py NOMBRE PUERTO PEER1 PEER2 ... [--start]")
        sys.exit(1)

    start = False
    args = sys.argv[1:]

    if "--start" in args:
        start = True
        args.remove("--start")

    nombre = args[0]
    puerto = int(args[1])
    peers = list(map(int, args[2:]))

    nodo = NodoP2P(nombre, puerto, peers)

    hilo_servidor = threading.Thread(target=nodo.iniciar_servidor, daemon=True)
    hilo_servidor.start()

    time.sleep(1)

    if start:
        nodo.lanzar_rumor_inicial()

    try:
        while nodo.activo:
            time.sleep(1)
    except KeyboardInterrupt:
        print(f"\n[{nombre}] Cerrando nodo...")
        nodo.activo = False


if __name__ == "__main__":
    main()
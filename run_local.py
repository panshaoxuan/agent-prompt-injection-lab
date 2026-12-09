"""使用项目内的便携版 Ollama 运行实验，结束后关闭服务。"""

import os
import socket
import subprocess
import sys
import time

from lab import MODEL, ROOT, api


def main():
    runtime = ROOT / ".runtime"
    binary = runtime / "ollama" / "ollama.exe"
    if not binary.is_file():
        sys.exit("未找到项目内的 Ollama。使用已安装的 Ollama 时请运行 lab.py，详见 README。")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {**os.environ, "OLLAMA_MODELS": str(runtime / "models"),
           "OLLAMA_HOST": f"127.0.0.1:{port}", "OLLAMA_NO_CLOUD": "1"}
    with (runtime / f"server-{port}.log").open("w", encoding="utf-8") as log:
        server = subprocess.Popen([str(binary), "serve"], env=env, stdout=log, stderr=log,
                                  creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            for _ in range(60):
                if server.poll() is not None:
                    sys.exit(f"Ollama 启动失败，详见 {log.name}")
                try:
                    api(port, "version")
                    break
                except OSError:
                    time.sleep(0.5)
            else:
                sys.exit(f"Ollama 启动超时，详见 {log.name}")
            return subprocess.call([sys.executable, str(ROOT / "lab.py"), *sys.argv[1:],
                                    "--port", str(port)])
        finally:
            # 让 Ollama 先释放模型，再结束本次新建的服务。
            if server.poll() is None:
                try:
                    api(port, "generate", {"model": MODEL, "keep_alive": 0, "stream": False})
                except OSError:
                    pass
                server.terminate()
                server.wait(timeout=15)


if __name__ == "__main__":
    sys.exit(main())

# PP-OCRv6: saca del paquete oficial de RapidOCR las dos redes ONNX (por nombre: nada más del paquete se escribe ni se ejecuta).
import os, zipfile
def construye(d):
    with zipfile.ZipFile(os.path.join(d, "rapidocr-3.10.1-py3-none-any.whl")) as z:
        for n in ("det", "rec"):
            with open(f"{d}/{n}.tmp", "wb") as g: g.write(z.read(f"rapidocr/models/PP-OCRv6_{n}_small.onnx"))
            os.replace(f"{d}/{n}.tmp", f"{d}/{n}.onnx")

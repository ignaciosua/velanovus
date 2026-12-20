# DeepFilterNet3: saca del paquete oficial las tres redes ONNX (por nombre: nada más del paquete se escribe).
import os, sys, tarfile
def construye(d):
    with tarfile.open(os.path.join(d, "DeepFilterNet3_onnx.tar.gz")) as t:
        for n in ("enc", "erb_dec", "df_dec"):
            with open(f"{d}/{n}.tmp", "wb") as g: g.write(t.extractfile(f"tmp/export/{n}.onnx").read())
            os.replace(f"{d}/{n}.tmp", f"{d}/{n}.onnx")

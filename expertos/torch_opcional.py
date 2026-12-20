# torch solo hace falta para los expertos con modelos propios de PyTorch. Sin él, los demás funcionan igual:
# este módulo entrega torch si está instalado o, si no, lo justo para que el orquestador sepa que no hay GPU.
try:
    import torch
except ImportError:
    import types
    class _SinMemoria(RuntimeError): pass
    _cero = lambda *a, **k: 0
    torch = types.SimpleNamespace(
        is_tensor=lambda x: False, FALTA=True,
        cuda=types.SimpleNamespace(is_available=lambda: False, is_initialized=lambda: False, empty_cache=_cero, memory_reserved=_cero,
                                   memory_allocated=_cero, max_memory_allocated=_cero, reset_peak_memory_stats=_cero, OutOfMemoryError=_SinMemoria))

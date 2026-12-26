---
name: mas-rapido
description: Hacer que un programa o función lenta tarde menos sin cambiar su resultado.
license: Apache-2.0
---
1. **Mide antes de tocar.** Corre lo lento con datos chicos y luego con el doble: si tarda cuatro veces más, hay un ciclo dentro de otro, y eso es lo que hay que quitar. Si tarda el doble, busca la línea cara con `python3 -m cProfile -s cumtime`.
2. **Guarda la versión original aparte**, en `/tmp`: es la que dice cuál es el resultado correcto.
3. **Quita el trabajo repetido.** Casi siempre basta una de estas:
   - buscar en una lista → un diccionario o conjunto por la clave que se compara;
   - comparar todos con todos → agrupar primero y mirar solo los del mismo grupo, u ordenar y mirar los vecinos;
   - el mismo cálculo para el mismo valor → calcularlo una vez por valor distinto;
   - pegar texto o listas en un ciclo → juntar al final.
4. **Conserva las reglas finas:** cuál gana en un empate, el orden de salida, límites incluidos o no, repetidos, vacíos y tipos. Lo que la original compara por separado va en tablas separadas: una sola tabla para dos clases de dato junta lo que no iba junto.
5. **Haz datos que choquen.** Al azar casi nunca sale el caso difícil. Lee cada comparación de la original y asegúrate de que tus datos la hacen verdadera, falsa y justo en el límite; usa los mismos pocos valores para **todos** los campos, para que el de uno coincida con el de otro, y mezcla `1` con `"1"` si los dos pueden llegar. Cuenta cuántas veces salió cada caso: uno en cero no se probó.
6. **Comprueba con un solo programa**, y no hagas más: compara contra la original con cientos de casos chicos al azar, donde salen todos los empates y límites, y mide una vez con el tamaño pedido. Copia esto:

    import importlib.util, random, time
    def carga(nombre, ruta):
        s = importlib.util.spec_from_file_location(nombre, ruta); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
    vieja, nueva = carga("vieja", "/tmp/original.py"), carga("nueva", "modulo.py")
    def datos(r, n):  # con pocos valores distintos, para que choquen
        return [{"id": i, "clave": r.randint(1, 3), "dia": r.randint(1, 9)} for i in range(n)]
    for s in range(400):
        x = datos(random.Random(s), s % 40)  # empieza con vacío y con uno
        assert nueva.funcion(x) == vieja.funcion(x), (s, x)
    x = datos(random.Random(1), 60000); t = time.time(); nueva.funcion(x); print("igual en 400 casos;", round(time.time() - t, 2), "s")

Si sale igual y tarda lo pedido, borra lo que pusiste para probar y termina. No hace falta correr la original con los datos grandes.

import re
NUM = {"un": 1, "una": 1, "uno": 1, "one": 1, "a": 1, "dos": 2, "two": 2, "tres": 3, "three": 3, "cuatro": 4, "four": 4, "cinco": 5, "five": 5, "seis": 6, "six": 6,
       "siete": 7, "seven": 7, "ocho": 8, "eight": 8, "nueve": 9, "nine": 9, "diez": 10, "ten": 10, "medio": 0.5, "half": 0.5}
def segundos(x):
    if isinstance(x, (int, float)) and not isinstance(x, bool): return int(x)
    t = str(x or "").lower()
    if re.search(r"\bminuto y medio\b|\ba minute and a half\b", t): return 90
    m = re.search(r"\b(\d+(?:[.,]\d+)?|" + "|".join(NUM) + r")\b[\s-]*(y medio\s*)?(min\w*|seg\w*|second\w*|s\b)(\s+y medio|\s+and a half)?", t)   # con unidad
    if m:
        n = (float(m[1].replace(",", ".")) if m[1][0].isdigit() else NUM[m[1]]) + (0.5 if m[2] or m[4] else 0)
        return int(n * 60) if m[3].startswith("min") else int(n)
    m = re.fullmatch(r"\s*(\d+)\s*", t)   # solo el numero: segundos
    return int(m[1]) if m else 30

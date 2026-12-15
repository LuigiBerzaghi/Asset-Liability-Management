"""Formatação de números no padrão brasileiro."""


def num(x: float | None, casas: int = 2) -> str:
    if x is None:
        return "—"
    s = f"{x:,.{casas}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def sinal(x: float, casas: int = 2) -> str:
    s = num(abs(x), casas)
    if abs(x) < 0.5 * 10 ** (-casas):
        return num(0, casas)
    return ("+" if x > 0 else "−") + s


def pct(x: float | None, casas: int = 2) -> str:
    if x is None:
        return "—"
    return num(x * 100, casas) + "%"

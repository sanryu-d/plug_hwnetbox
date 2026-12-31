"""Pure rules, also testable without NetBox."""
def validate_movement(kind, quantity, source, destination, supplier):
    if not isinstance(quantity, int) or quantity <= 0:
        raise ValueError("La quantità deve essere positiva.")
    if kind in {"receive", "recover", "adjust_in"}:
        if source is not None or destination is None:
            raise ValueError("Indicare solo l'ubicazione di destinazione.")
    elif kind in {"issue", "adjust_out"}:
        if source is None or destination is not None:
            raise ValueError("Indicare solo l'ubicazione di origine.")
    elif kind == "transfer":
        if source is None or destination is None or source == destination:
            raise ValueError("Indicare due ubicazioni diverse.")
    else:
        raise ValueError("Operazione non valida.")
    if kind == "receive" and supplier is None:
        raise ValueError("Per il carico da acquisto indicare il fornitore.")
    if kind != "receive" and supplier is not None:
        raise ValueError("Il fornitore è previsto solo per il carico da acquisto.")

def next_balance(current, delta):
    result = current + delta
    if result < 0:
        raise ValueError("Quantità insufficiente a magazzino.")
    if result > 2147483647:
        raise ValueError("Quantità oltre il limite consentito.")
    return result

def stock_status(quantity, minimum):
    if quantity == 0: return "Esaurito"
    if quantity < minimum: return "Sotto scorta"
    return "OK"

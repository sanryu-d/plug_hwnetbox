"""Pure inventory invariants shared by forms, services and tests."""
def normalize_serial(value):
    value = value.strip()
    token = "".join(c for c in value.lower() if c.isalnum())
    if token in {"", "na", "none", "null", "unknown", "notavailable", "notspecified", "tobefilledbyoem",
                 "defaultstring", "systemserialnumber", "notapplicable", "noserial", "notset", "undefined"}:
        return ""
    if set(token) == {"0"} or len(token) >= 6 and set(token) == {"f"}:
        return ""
    return value


def validate_movement(kind, quantity, source, destination, supplier):
    if type(quantity) is not int or quantity <= 0:
        raise ValueError("Quantity must be positive.")
    if kind in {"receive", "recover", "adjust_in"}:
        if source is not None or destination is None:
            raise ValueError("Select only the destination bin.")
    elif kind in {"issue", "adjust_out"}:
        if source is None or destination is not None:
            raise ValueError("Select only the source bin.")
    elif kind == "transfer":
        if source is None or destination is None or source == destination:
            raise ValueError("Select two different bins.")
    else:
        raise ValueError("Invalid movement.")
    if (kind == "receive") != (supplier is not None):
        raise ValueError("Supplier is required for purchases only.")


def next_balance(current, delta):
    result = current + delta
    if not 0 <= result <= 2147483647:
        raise ValueError("Insufficient stock or quantity out of range.")
    return result


def stock_status(quantity, minimum):
    if not quantity:
        return "Out of Stock"
    return "Low Stock" if quantity < minimum else "Available"

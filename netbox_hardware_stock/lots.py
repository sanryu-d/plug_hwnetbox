"""FIFO attribution for bulk items only. Asset identity is held separately."""
from collections import defaultdict, deque


def available_lots(movements):
    bins = defaultdict(deque)
    for m in movements:
        if m.asset_id and m.kind != "identify":
            continue
        if not m.source_id:
            bins[m.destination_id].append([m.supplier_id, m.quantity])
            continue
        queue = bins[m.source_id]
        qty = m.quantity
        while qty:
            if not queue:
                raise ValueError("Insufficient bulk stock. Use the individual asset action for tracked units.")
            lot = queue[0]
            if m.kind == "identify":
                lot = next((x for x in queue if x[0] == m.supplier_id), None)
                if not lot:
                    raise ValueError("No matching bulk unit remains.")
            taken = min(lot[1], qty)
            if m.kind == "transfer":
                bins[m.destination_id].append([lot[0], taken])
            lot[1] -= taken
            qty -= taken
            if not lot[1]:
                queue.remove(lot)
    totals = defaultdict(int)
    for location, queue in bins.items():
        for supplier, qty in queue:
            totals[location, supplier] += qty
    return totals

# hardware/pt1000.py
def resistance_to_temperature(R, R0=1000.0):
    """Callendar-Van Dusen PT1000 → °C"""
    A = 3.9083e-3
    B = -5.775e-7
    return (-A + (A**2 - 4*B*(1 - R/R0))**0.5) / (2*B)
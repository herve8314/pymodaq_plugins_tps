import numpy as np
from pymodaq.extensions.pid.utils import PIDModelGeneric
from pymodaq.utils.data import DataToActuators, DataActuator
from pymodaq_data import DataToExport
from pymodaq_plugins_tps.hardware.pt1000 import resistance_to_temperature

class PIDModelKepcoHeater(PIDModelGeneric):
    """PID model pour contrôle de température via Kepco + Keithley.

    Capteur  : DAQ_0DViewer_Keithley6500 (température en °C via PT1000)
    Actionneur : DAQ_Move_NIDAQmxKepco (tension ±10V → courant Kepco)
    """

    limits = dict(max=dict(state=True, value=10.0),
                  min=dict(state=True, value=-10.0))
    konstants = dict(kp=0.1, ki=0.01, kd=0.0)

    actuators_name = ["Kepco"]
    detectors_name = ["Keithley6500"]

    Nsetpoints = 1
    setpoint_ini = [20.0]       # température initiale en °C
    setpoints_names = ['Temperature (°C)']

    def __init__(self, pid_controller):
        super().__init__(pid_controller)

    def update_settings(self, param):
        pass

    def ini_model(self):
        super().ini_model()

    def convert_input(self, measurements: DataToExport) -> DataToExport:
        """Extrait la température mesurée par le Keithley."""
        #print("convert_input appelee")
        #print(f"Noms: {[d.name for d in measurements.data]}")
        try:
            data = measurements.data[0]
            R = float(data.data[0].flat[0])
            # print(f"R = {R:.4f} Ohm")
            T = resistance_to_temperature(R)
            # print(f"T = {T:.2f} °C")
            from pymodaq_data.data import DataCalculated
            return DataToExport('input',
                                data=[DataCalculated('Temperature',
                                data=[np.atleast_1d(T)])])
        except Exception as e:
            print(f"ERREUR convert_input: {e}")
            import traceback
            traceback.print_exc()
            raise
            return DataToExport('input',
                data=[measurements.get_data_from_name(self.detectors_name[0])])

    def convert_output(self, outputs: list[float], dt: float, stab=True) -> DataToActuators:
        """Convertit la sortie PID en tension pour le Kepco (mode absolu)."""
        print("convert output")
        return DataToActuators('Kepco',
            mode='abs',
            data=[DataActuator(
                name=self.actuators_name[0],
                data=[np.atleast_1d(outputs[0])]  # tension directe en V
            )])

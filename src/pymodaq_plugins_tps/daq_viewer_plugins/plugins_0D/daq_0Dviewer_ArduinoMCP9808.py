import numpy as np
import time
import serial
import serial.tools.list_ports

from pymodaq_utils.utils import ThreadCommand
from pymodaq_data.data import DataToExport
from pymodaq_gui.parameter import Parameter
from pymodaq.control_modules.viewer_utility_classes import (
    DAQ_Viewer_base, comon_parameters, main)
from pymodaq.utils.data import DataFromPlugins


class DAQ_0DViewer_ArduinoMCP9808(DAQ_Viewer_base):
    """Driver PyMoDAQ pour le capteur de temperature MCP9808 via Arduino.

    Instruments compatibles : Arduino Uno + MCP9808
    Communication           : port serie USB (pyserial)
    Resolution              : 0.0625 degC
    Format serie            : 'T:22.1875' a 9600 baud
    """

    params = comon_parameters + [
        {'title': 'Port serie', 'name': 'port', 'type': 'list',
         'limits': ['COM6', 'COM3', 'COM4', 'COM5'],
         'value': 'COM6'},
        {'title': 'Baud rate', 'name': 'baudrate', 'type': 'list',
         'limits': [9600, 115200], 'value': 9600},
        {'title': 'Timeout (s)', 'name': 'timeout', 'type': 'float',
         'value': 2.0},
    ]

    def ini_attributes(self):
        self.controller: serial.Serial = None

    def ini_detector(self, controller=None):
        """Ouvre le port serie et verifie la presence du MCP9808."""
        if self.is_master:
            try:
                self.controller = serial.Serial(
                port=self.settings['port'],
                baudrate=self.settings['baudrate'],
                timeout=self.settings['timeout']
                )
                time.sleep(2.5)
                self.controller.reset_input_buffer()
                line = self.controller.readline().decode('utf-8').strip()
                if not line.startswith('T:'):
                    raise ValueError(f"Reponse inattendue : {repr(line)}")
                temp = float(line.split(':')[1])
                initialized = True
                info = f"Connecte : MCP9808, T={temp:.4f} degC"
            except Exception as e:
                initialized = False
                info = f"Erreur : {str(e)}"
                self.emit_status(ThreadCommand('Update_Status', [info])) # renvoie le signal, paradigme Qt
        else:
            self.controller = controller
            initialized = True
            info = "Slave mode"

        self.dte_signal_temp.emit(DataToExport(
            name='ArduinoMCP9808',
            data=[DataFromPlugins(
                name='Temperature',
                data=[np.array([temp])],
                dim='Data0D',
                labels=['Temperature (degC)'])]))
        return info, initialized

    def close(self):
        """Ferme le port serie."""
        if self.is_master and self.controller is not None:
            try:
                self.controller.close()
            except Exception as e:
                self.emit_status(ThreadCommand(
                    'Update_Status', [f'Fermeture : {str(e)}']))

    def grab_data(self, Naverage=1, **kwargs):
        """Lit une mesure de temperature depuis le port serie."""
        try:
            line = self.controller.readline().decode('utf-8').strip()
            if not line.startswith('T:'):
                raise ValueError(f"Format inattendu : {repr(line)}")
            temp = float(line.split(':')[1])
            self.dte_signal.emit(DataToExport(
                                                name='ArduinoMCP9808',
                                                data=[DataFromPlugins(
                                                name='Temperature',
                                                data=[np.array([temp])],
                                                dim='Data0D',
                                                labels=['Temperature (degC)'])]))
        except Exception as e:
            self.emit_status(ThreadCommand(
                'Update_Status', [f'Erreur lecture : {str(e)}']))
    
    def commit_settings(self, param: Parameter):
        """Pas de parametres dynamiques pour ce driver."""
        pass

    def stop(self):
        return ''


if __name__ == '__main__':
    main(__file__)
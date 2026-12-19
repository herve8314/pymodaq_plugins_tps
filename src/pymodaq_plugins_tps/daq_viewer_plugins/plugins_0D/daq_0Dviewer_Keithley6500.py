import numpy as np
import time
import pyvisa

from pymodaq_utils.utils import ThreadCommand
from pymodaq_data.data import DataToExport
from pymodaq_gui.parameter import Parameter

from pymodaq.control_modules.viewer_utility_classes import DAQ_Viewer_base, comon_parameters, main
from pymodaq.utils.data import DataFromPlugins

#  TODO:
#  Replace the following fake import with the import of the real Python wrapper of your instrument. Here we suppose that
#  the wrapper is in the hardware directory, but it could come from an external librairy like pylablib or pymeasure.
#from pymodaq_plugins_template.hardware.python_wrapper_file_of_your_instrument import PythonWrapperObjectOfYourInstrument


# TODO:
# (1) change the name of the following class to DAQ_0DViewer_TheNameOfYourChoice
# (2) change the name of this file to daq_0Dviewer_TheNameOfYourChoice ("TheNameOfYourChoice" should be the SAME
#     for the class name and the file name.)
# (3) this file should then be put into the right folder, namely IN THE FOLDER OF THE PLUGIN YOU ARE DEVELOPING:
#     pymodaq_plugins_my_plugin/daq_viewer_plugins/plugins_0D

PRESETS = {
            'VOLT:DC': {'nplc': 2,  'autozero': True,  'filter_type': 'REP', 'filter_count': 2},
            'VOLT:AC': {'nplc': 1,  'autozero': False, 'filter_type': 'MOV', 'filter_count': 3},
            'CURR:DC': {'nplc': 2,  'autozero': True,  'filter_type': 'REP', 'filter_count': 2},
            'CURR:AC': {'nplc': 1,  'autozero': False, 'filter_type': 'MOV', 'filter_count': 3},
            'RES':     {'nplc': 2,  'autozero': True,  'filter_type': 'REP', 'filter_count': 2},
            'FRES':    {'nplc': 2,  'autozero': True,  'filter_type': 'REP', 'filter_count': 2},
            'TEMP':    {'nplc': 2,  'autozero': False,  'filter_type': 'MOV', 'filter_count': 2},
            }

class DAQ_0DViewer_Keithley6500(DAQ_Viewer_base):
    """ Instrument plugin class for a OD viewer.
    
    This object inherits all functionalities to communicate with PyMoDAQ’s DAQ_Viewer module through inheritance via
    DAQ_Viewer_base. It makes a bridge between the DAQ_Viewer module and the Python wrapper of a particular instrument.

    TODO Complete the docstring of your plugin with:
        * The set of instruments that should be compatible with this instrument plugin.
        * With which instrument it has actually been tested.
        * The version of PyMoDAQ during the test.
        * The version of the operating system.
        * Installation instructions: what manufacturer’s drivers should be installed to make it run?

    Attributes:
    -----------
    controller: object
        The particular object that allow the communication with the hardware, in general a python wrapper around the
         hardware library.
         
    # TODO add your particular attributes here if any

    """
    # Presets optimisés pour une bande passante de ~0.5 s
    

    class DAQ_0DViewer_Keithley6500(DAQ_Viewer_base):
        """Driver PyMoDAQ pour le DMM Keithley 6500.
            Instruments compatibles : Keithley DMM6500, DAQ6510
            Testé avec : DMM6500
            Version PyMoDAQ : 5.x
            OS : Windows 11
            Prérequis : pyvisa, pyvisa-py
            Communication : TCP/IP, port 5025 (SCPI raw socket)
            Bande passante typique : ~2 Hz (0.5 s par point)
        """

    params = comon_parameters + [
        {'title': 'IP Address', 'name': 'ip_address', 'type': 'str', 'value': '192.168.0.51'},
        {'title': 'Measurement type', 'name': 'meas_type', 'type': 'list',
         'limits': ['VOLT:DC', 'VOLT:AC', 'CURR:DC', 'CURR:AC', 'RES', 'FRES', 'TEMP'],
         'value': 'FRES'},
        {'title': 'NPLC', 'name': 'nplc', 'type': 'float', 'value': 5.0,
         'limits': (0.001, 100)},
        {'title': 'Autozero', 'name': 'autozero', 'type': 'bool', 'value': True},
        {'title': 'Filter', 'name': 'filter_group', 'type': 'group', 'children': [
            {'title': 'Enable', 'name': 'filter_on', 'type': 'bool', 'value': True},
            {'title': 'Type', 'name': 'filter_type', 'type': 'list',
             'limits': ['REP', 'MOV'], 'value': 'REP'},
            {'title': 'Count', 'name': 'filter_count', 'type': 'int', 'value': 2,
             'limits': (1, 100)},]},
        {'title': 'Temperature sensor', 'name': 'temp_group', 'type': 'group', 'children': [
        {'title': 'Sensor type', 'name': 'sensor_type', 'type': 'list',
        'limits': ['PT100', 'PT1000', 'Thermistor_10k'], 'value': 'PT100'},
        {'title': 'Wiring', 'name': 'wiring', 'type': 'list',
        'limits': ['2-wire', '4-wire'], 'value': '2-wire'},]},
    ]

    def ini_attributes(self):
        self.controller: pyvisa.resources.TCPIPInstrument = None

    def _check_error(self):
        """Vérifie le registre d'erreurs du DMM6500.

        Raises
        ------
        Exception
            Si le DMM6500 signale une erreur SCPI.
        """
        response = self.controller.query(':SYST:ERR?')
        code, message = response.split(',', 1)
        if int(code) != 0:
            raise Exception(f"DMM6500 erreur SCPI {code}: {message.strip()}")

    def _write(self, command: str):
        """Envoie une commande SCPI et vérifie les erreurs.

        Parameters
        ----------
        command: str
            Commande SCPI à envoyer.
        """
        self.controller.write(command)
        self._check_error()

    def _apply_temp_config(self):
        """Configure le DMM6500 pour la mesure de température."""
        sensor = self.settings.child('temp_group', 'sensor_type').value()
        wiring = self.settings.child('temp_group', 'wiring').value()

        if sensor in ('PT100', 'PT1000'):
            # RTD 2 ou 4 fils
            transducer = 'FRTD' if wiring == '4-wire' else 'RTD'
            self.controller._write(f':SENS:TEMP:TRAN {transducer}')
            self.controller._write(f':SENS:TEMP:RTD:TYPE {sensor}')
           

        elif sensor == 'Thermistor_10k':
            self.controller._write(':SENS:TEMP:TRAN THER')
            self.controller._write(':SENS:TEMP:THER:TYPE 10000')

        self.controller._write('SENS:TEMP:UNIT CEL')

    def _apply_config(self, meas_type: str):
        """Applique le preset SCPI pour un type de mesure donné."""
        p = PRESETS[meas_type]

        # Mettre à jour les paramètres affichés dans l'interface
        self.settings.child('nplc').setValue(p['nplc'])
        self.settings.child('autozero').setValue(p['autozero'])
        self.settings.child('filter_group', 'filter_type').setValue(p['filter_type'])
        self.settings.child('filter_group', 'filter_count').setValue(p['filter_count'])

        # Chemin court SCPI du DMM6500 (sans le sous-type DC/AC)
        # VOLT:DC → VOLT, CURR:DC → CURR, RES → RES, FRES → FRES, TEMP → TEMP
        scpi_base = meas_type.split(':')[0]  # ex: 'VOLT:DC' → 'VOLT'

        self._write(f':SENS:FUNC "{meas_type}"')
        self._write(f':SENS:{scpi_base}:NPLC {p["nplc"]}')
        az = 'ON' if p['autozero'] else 'OFF'
        self._write(f':SENS:{scpi_base}:AZER {az}')
        self._write(f':SENS:{scpi_base}:AVER:TCON {p["filter_type"]}')
        self._write(f':SENS:{scpi_base}:AVER:COUN {p["filter_count"]}')
        self._write(f':SENS:{scpi_base}:AVER ON')
        #self._write(f':SENS:{scpi_base}:DIG 6')

        # Configuration spécifique température
        if meas_type == 'TEMP':
            self._apply_temp_config()
       

    def ini_detector(self, controller=None):
        """Ouvre la connexion VISA et applique le preset initial."""
        if self.is_master:
            try:
                rm = pyvisa.ResourceManager()
                self.controller = rm.open_resource(
                    f"TCPIP::{self.settings['ip_address']}::5025::SOCKET"
                    )
                self.controller.read_termination = '\n'
                self.controller.write_termination = '\n'
                self.controller.timeout = 10000
                time.sleep(0.5) 
                self._write('*RST')
                self.controller.write('*CLS')
                time.sleep(1)
                # Vider le registre d'erreurs après le reset
                # self.controller.query(':SYST:ERR?')  # lecture sans vérification
                idn = self.controller.query('*IDN?')
                self._apply_config(self.settings['meas_type'])
                initialized = True
                info = f"Connecté : {idn.strip()}"
            except Exception as e:
                initialized = False
                info = f"Erreur initialisation : {str(e)}"
                self.emit_status(ThreadCommand('Update_Status', [info]))
        else:
            self.controller = controller
            initialized = True
            info = "Slave mode"

        self.dte_signal_temp.emit(DataToExport(name='Keithley6500',
                                           data=[DataFromPlugins(
                                               name=self.settings['meas_type'],
                                               data=[np.array([0.0])],
                                               dim='Data0D',
                                               labels=[self.settings['meas_type']])]))
        return info, initialized

    def close(self):
        """Ferme la connexion VISA."""
        if self.is_master and self.controller is not None:
            # Remettre en acquisition continue locale
            # self.controller.write(':INIT:CONT ON') # semble ne pas marcher !!
            # Libérer le contrôle distant
            # self.controller.write(':SYST:LOC') # ne fonctionne pas en TCPIP
            try:
                self.controller.close()
            except Exception as e:
                self.emit_status(ThreadCommand('Update_Status',
                        [f'Fermeture : {str(e)}']))
                
    def grab_data(self, Naverage=1, **kwargs):
        """Déclenche une mesure et envoie la valeur à PyMoDAQ."""
        raw = self.controller.query('READ?')
        result = float(raw)

        self.dte_signal.emit(DataToExport(name='Keithley6500',
                                          data=[DataFromPlugins(
                                              name=self.settings['meas_type'],
                                              data=[np.array([result])],
                                              dim='Data0D',
                                              labels=[self.settings['meas_type']])]))

    def commit_settings(self, param: Parameter):
        """Applique un changement de paramètre dans l'interface."""
        meas_type = self.settings['meas_type']
        scpi_base = meas_type.split(':')[0]  # 'VOLT:DC' → 'VOLT'

        if param.name() == 'meas_type':
            self._apply_config(param.value())

        elif param.name() == 'nplc':
            self._write(f':SENS:{scpi_base}:NPLC {param.value()}')

        elif param.name() == 'autozero':
            az = 'ON' if param.value() else 'OFF'
            self._write(f':SENS:{scpi_base}:AZER {az}')

        elif param.name() in ('filter_on', 'filter_type', 'filter_count'):
            on = 'ON' if self.settings.child('filter_group', 'filter_on').value() else 'OFF'
            ftype = self.settings.child('filter_group', 'filter_type').value()
            fcount = self.settings.child('filter_group', 'filter_count').value()
            self._write(f':SENS:{scpi_base}:AVER:TCON {ftype}')
            self._write(f':SENS:{scpi_base}:AVER:COUN {fcount}')
            self._write(f':SENS:{scpi_base}:AVER {on}')

        elif param.name() in ('sensor_type', 'wiring'):
            if meas_type == 'TEMP':
                self._apply_temp_config()
       

    def stop(self):
        return ''


if __name__ == '__main__':
    main(__file__)
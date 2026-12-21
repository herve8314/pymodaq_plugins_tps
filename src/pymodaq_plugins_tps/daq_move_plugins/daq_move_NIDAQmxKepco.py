"""Plugin DAQ_Move pour piloter une alimentation Kepco via une sortie AO NI-DAQmx.

Carte : PXIe-6124, sortie ao0, plage ±10V
Boîtier : BNC-2090, connecteur DAC0OUT
Kepco : BOP 20-10M, commande ±10V → ±20V / ±10A
"""
from pymodaq.control_modules.move_utility_classes import DAQ_Move_base, DataActuator, DataActuatorType
from pymodaq.utils.logger import get_module_name, set_logger
from pymodaq.utils.parameter import Parameter
from pymodaq_utils.utils import ThreadCommand

from pymodaq_plugins_daqmx.hardware.national_instruments.api import NIDAQSystem, ChannelKind
from pymodaq_plugins_daqmx.hardware.national_instruments.api.channels import AOVoltage
from pymodaq_plugins_daqmx.hardware.national_instruments.api.config import TaskConfig
from pymodaq_plugins_daqmx.hardware.national_instruments.api.tasks import AnalogOutputTask
from pymodaq.control_modules.move_utility_classes import (
    DAQ_Move_base, comon_parameters_fun, DataActuator, DataActuatorType
)
logger = set_logger(get_module_name(__file__))


class DAQ_Move_NIDAQmxKepco(DAQ_Move_base):
    """Sortie tension AO NI-DAQmx pour piloter une alimentation Kepco.

    Paramètres configurables :
    - channel : canal AO (ex. PXI1Slot2/ao0)
    - volt_min / volt_max : plage de tension (±10V par défaut)
    """

    is_multiaxes = False
    _axis_names = ['voltage']
    data_actuator_type = DataActuatorType.DataActuator
    _epsilon = 0.0002  # résolution ~6 bits sur 16 bits, largement suffisant

    # Paramètres affichés dans l'interface PyMoDAQ
    params =  [
        {'title': 'Channel AO', 'name': 'ao_channel',
         'type': 'list', 'limits': [], 'value': 'PXI1Slot2/ao0'},
        {'title': 'Volt min (V)', 'name': 'volt_min',
         'type': 'float', 'value': -10.0},
        {'title': 'Volt max (V)', 'name': 'volt_max',
         'type': 'float', 'value': 10.0},
    ] + comon_parameters_fun(is_multiaxes, axis_names=_axis_names, epsilon=_epsilon)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Remplir la liste des channels AO disponibles
        try:
            ao_channels = NIDAQSystem().all_channels(ChannelKind.AO)
            self.settings.child('ao_channel').setLimits(ao_channels)
        except Exception as e:
            logger.warning(f'Impossible de lister les channels AO : {e}')

    def ini_attributes(self):
        self.controller = None  # AnalogOutputTask
        self.level = 0.0        # dernière tension écrite

    def _make_task(self) -> AnalogOutputTask:
        """Crée la tâche AO depuis les settings."""
        channel_name = self.settings['ao_channel']
        volt_min = self.settings['volt_min']
        volt_max = self.settings['volt_max']
        channel = AOVoltage(name=channel_name, min_val=volt_min, max_val=volt_max)
        config = TaskConfig(channels=[channel])
        return AnalogOutputTask(config)

    def _send(self, level: float) -> None:
        """Écrit la tension sur la sortie AO et mémorise la valeur."""
        self.controller.write_analog(level)
        self.level = level

    def ini_stage(self, controller=None):
        """Initialisation : crée la tâche et met la sortie à 0V."""
        try:
            self.controller = self._make_task()
            self._send(0.0)
            self.settings.child('bounds', 'is_bounds').setValue(True)
            self.settings.child('bounds', 'min_bound').setValue(self.settings['volt_min'])
            self.settings.child('bounds', 'max_bound').setValue(self.settings['volt_max'])
            return 'Kepco AO ready', True
        except Exception as e:
            logger.error(f'ini_stage error: {e}')
            return str(e), False

    def close(self):
        """Fermeture : remet à 0V et libère la tâche."""
        if self.controller is not None:
            try:
                self._send(0.0)
            except Exception:
                pass
            self.controller.close()
            self.controller = None

    def commit_settings(self, param: Parameter):
        """Recrée la tâche si le channel ou les limites changent."""
        if param.name() in ('ao_channel', 'volt_min', 'volt_max'):
            if self.controller is not None:
                self.close()
                self.controller = self._make_task()
                self._send(0.0)

    def get_actuator_value(self) -> DataActuator:
        """Retourne la dernière tension écrite."""
        return DataActuator(data=self.level, units=self.axis_unit)

    def move_abs(self, value: DataActuator):
        """Déplace la sortie à la valeur absolue demandée."""
        value = self.check_bound(value)
        level = float(value.value(self.axis_unit))
        self.target_value = DataActuator(data=level, units=self.axis_unit)
        self._send(level)
        self.move_done()

    def move_rel(self, value: DataActuator):
        """Déplace la sortie relativement à la position courante."""
        self.move_abs(DataActuator(data=self.level + float(value.value(self.axis_unit)),
                                   units=self.axis_unit))

    def move_home(self):
        """Remet la sortie à 0V."""
        self.move_abs(DataActuator(data=0.0, units=self.axis_unit))

    def stop_motion(self):
        pass  # tension écrite instantanément, rien à arrêter
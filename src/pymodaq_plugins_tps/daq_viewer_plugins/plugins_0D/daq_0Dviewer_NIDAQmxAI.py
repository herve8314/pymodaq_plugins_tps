"""Plugin DAQ_0DViewer pour lecture d'une entrée analogique NI-DAQmx.

Carte : PXIe-6124, entrée ai0, plage ±10V
Avec gain configurable pour pont diviseur ou amplificateur.
Exemple : lecture tension Kepco ±20V via pont diviseur ×0.5 → gain=2.0
"""
from pymodaq.utils.daq_utils import ThreadCommand
from pymodaq.utils.data import DataFromPlugins, DataToExport
from pymodaq.control_modules.viewer_utility_classes import DAQ_Viewer_base, comon_parameters

from pymodaq_plugins_daqmx.hardware.national_instruments.api import NIDAQSystem, ChannelKind
from pymodaq_plugins_daqmx.hardware.national_instruments.api.channels import AIVoltage
from pymodaq_plugins_daqmx.hardware.national_instruments.api.config import TaskConfig
from pymodaq_plugins_daqmx.hardware.national_instruments.api.tasks import AnalogInputTask


class DAQ_0DViewer_NIDAQmxAI(DAQ_Viewer_base):
    """Lecture d'une voie AI NI-DAQmx avec gain configurable."""

    params =  comon_parameters + [
        {'title': 'Channel AI', 'name': 'ai_channel',
         'type': 'list', 'limits': [], 'value': 'PXI1Slot2/ai0'},
        {'title': 'Volt min (V)', 'name': 'volt_min',
         'type': 'float', 'value': -10.0},
        {'title': 'Volt max (V)', 'name': 'volt_max',
         'type': 'float', 'value': 10.0},
        {'title': 'Gain (V_réel/V_lu)', 'name': 'gain',
         'type': 'float', 'value': 2.0,
         'tip': 'Ex: pont diviseur ÷2 → gain=2 pour retrouver la vraie tension'},
        {'title': 'Unité', 'name': 'unit',
         'type': 'str', 'value': 'V'},
        {'title': 'Label', 'name': 'label',
         'type': 'str', 'value': 'U_Kepco'},
    ] 

    def ini_attributes(self):
        self.controller = None

    def ini_detector(self, controller=None):
        try:
            import nidaqmx
            # Juste vérifier que la voie existe
            with nidaqmx.Task() as task:
                task.ai_channels.add_ai_voltage_chan(
                        self.settings['ai_channel'],
                        min_val=self.settings['volt_min'],
                        max_val=self.settings['volt_max']
                        )
                # Lister les channels disponibles
                ai_channels = NIDAQSystem().all_channels(ChannelKind.AI)
                self.settings.child('ai_channel').setLimits(ai_channels)
                return 'NIDAQmx AI ready', True
        except Exception as e:
            return str(e), False

    def close(self):
        pass  # pas de tâche persistante à fermer
   
    def _make_task(self):
        from nidaqmx.constants import TerminalConfiguration
        channel = AIVoltage(
            name=self.settings['ai_channel'],
            min_val=self.settings['volt_min'],
            max_val=self.settings['volt_max'],
        )
        config = TaskConfig(channels=[channel])
        return AnalogInputTask(config)


    def grab_data(self, Naverage=1, **kwargs):
        try:
            import nidaqmx
            with nidaqmx.Task() as task:
                task.ai_channels.add_ai_voltage_chan(
                        self.settings['ai_channel'],
                        min_val=self.settings['volt_min'],
                        max_val=self.settings['volt_max']
                         )
                task.start()
                raw = task.read()
                task.stop()
        
                value = float(raw) * self.settings['gain']
        
            self.dte_signal.emit(DataToExport('NIDAQmxAI', data=[
                    DataFromPlugins(
                            name=self.settings['label'],
                            data=[value],
                            dim='Data0D',
                            labels=[self.settings['label']],
                            units=[self.settings['unit']],
                            )
                            ]))
         except Exception as e:
            self.emit_status(ThreadCommand('Update_Status', [str(e), 'log']))

    def commit_settings(self, param):
        if param.name() in ('ai_channel', 'volt_min', 'volt_max'):
            if self.controller is not None:
                self.controller.close()
                self.controller = self._make_task()
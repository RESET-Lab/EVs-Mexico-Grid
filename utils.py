import yaml
import os
from typing import Union
from models import InputConfig, ScenarioConfigDict


class ReadConfig:
    def __init__(self, path_cfg, name_cfg):
        self.path_cfg = path_cfg
        self.name_cfg = name_cfg

    def get_cfg(self):
        """Get configuration as dictionary (backward compatibility)."""
        fpath_cfg = os.path.join(self.path_cfg, self.name_cfg).replace("\\", "/")
        try:
            with open(fpath_cfg, 'r') as stream:
                try:
                    return yaml.safe_load(stream)
                except yaml.YAMLError as e:
                    print(e)
                    return {}
        except FileNotFoundError:
            return {}
        except Exception as e:
            print(e)
            return {}

    def get_input_config(self) -> InputConfig:
        """Get input configuration as Pydantic model."""
        fpath_cfg = os.path.join(self.path_cfg, self.name_cfg).replace("\\", "/")
        try:
            with open(fpath_cfg, 'r') as stream:
                try:
                    data = yaml.safe_load(stream)
                    return InputConfig(**data)
                except yaml.YAMLError as e:
                    print(f"Error loading YAML: {e}")
                    return InputConfig()  # Return default config
                except Exception as e:
                    print(f"Error creating InputConfig: {e}")
                    return InputConfig()  # Return default config
        except FileNotFoundError:
            return InputConfig()
        except Exception as e:
            print(f"Error reading file: {e}")
            return InputConfig()

    def get_scenario_config(self) -> ScenarioConfigDict:
        """Get scenario configuration as Pydantic model."""
        fpath_cfg = os.path.join(self.path_cfg, self.name_cfg).replace("\\", "/")
        try:
            with open(fpath_cfg, 'r') as stream:
                try:
                    data = yaml.safe_load(stream)
                    return ScenarioConfigDict.from_yaml_dict(data)
                except yaml.YAMLError as e:
                    print(f"Error loading YAML: {e}")
                    return ScenarioConfigDict()
                except Exception as e:
                    print(f"Error creating ScenarioConfigDict: {e}")
                    return ScenarioConfigDict()
        except FileNotFoundError:
            return ScenarioConfigDict()
        except Exception as e:
            print(f"Error reading file: {e}")
            return ScenarioConfigDict()

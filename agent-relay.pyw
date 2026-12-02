#!/usr/bin/env python3
"""Windowless launcher for Agent Relay on Windows."""
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import os
from pathlib import Path
import sys


def main():
    os.environ["AGENT_RELAY_GUI"] = "1"
    script = Path(__file__).resolve().with_name("agent-relay")
    loader = SourceFileLoader("agent_relay_cli", str(script))
    spec = spec_from_loader(loader.name, loader, origin=str(script))
    module = module_from_spec(spec)
    module.__file__ = str(script)
    loader.exec_module(module)
    code = module.main()
    return code


if __name__ == "__main__":
    sys.exit(main())

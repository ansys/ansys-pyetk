.. image:: https://raw.githubusercontent.com/ansys/ansys-pyetk/main/doc/source/_static/banner.svg
   :alt: PyETK: pick a core, define the winding, and build the transformer model in AEDT.
   :width: 100%

Electronic Transformer Toolkit (PyETK)
======================================

|pyansys| |PythonVersion| |GH-CI| |Apache| |coverage| |ruff|

.. |pyansys| image:: https://img.shields.io/badge/Py-Ansys-ffc107.svg?logo=data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAIAAACQkWg2AAABDklEQVQ4jWNgoDfg5mD8vE7q/3bpVyskbW0sMRUwofHD7Dh5OBkZGBgW7/3W2tZpa2tLQEOyOzeEsfumlK2tbVpaGj4N6jIs1lpsDAwMJ278sveMY2BgCA0NFRISwqkhyQ1q/Nyd3zg4OBgYGNjZ2ePi4rB5loGBhZnhxTLJ/9ulv26Q4uVk1NXV/f///////69du4Zdg78lx//t0v+3S88rFISInD59GqIH2esIJ8G9O2/XVwhjzpw5EAam1xkkBJn/bJX+v1365hxxuCAfH9+3b9/+////48cPuNehNsS7cDEzMTAwMMzb+Q2u4dOnT2vWrMHu9ZtzxP9vl/69RVpCkBlZ3N7enoDXBwEAAA+YYitOilMVAAAAAElFTkSuQmCC
   :target: https://docs.pyansys.com/
   :alt: PyAnsys

.. |PythonVersion| image:: https://img.shields.io/badge/python-3.12+-blue.svg
   :target: https://www.python.org/downloads/

.. |GH-CI| image:: https://github.com/ansys/ansys-pyetk/actions/workflows/ci-main.yml/badge.svg
   :target: https://github.com/ansys/ansys-pyetk/actions/workflows/ci-main.yml

.. |Apache| image:: https://img.shields.io/badge/License-Apache%202.0-blue.svg
   :target: https://opensource.org/licenses/Apache-2.0

.. |coverage| image:: https://codecov.io/gh/ansys/ansys-pyetk/branch/main/graph/badge.svg
   :target: https://codecov.io/gh/ansys/ansys-pyetk

.. |ruff| image:: https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json
   :target: https://github.com/astral-sh/ruff
   :alt: Ruff

**PyETK** builds wound and planar transformer models in
`Ansys Electronics Desktop <https://www.ansys.com/products/electronics>`_ (AEDT) with the
Maxwell solver. Pick a core from the TDK, Philips or Ferroxcube catalogs or enter custom
dimensions, define the windings layer by layer and how they connect, then let the toolkit
create the geometry, the excitations and the setup in AEDT. Use it from the desktop app or
from Python. It requires AEDT 2025 R2 or later.

.. list-table::
   :widths: 50 50

   * - .. image:: https://raw.githubusercontent.com/ansys/ansys-pyetk/main/doc/source/_static/pyetk-toolkit-builder.svg
          :alt: PyETK desktop app with the core, winding, bobbin and electrical settings

       **Set up the transformer in one view**
     - .. image:: https://raw.githubusercontent.com/ansys/ansys-pyetk/main/doc/source/_static/menu-core.svg
          :alt: Core panel with supplier, type, model, material and the D1 to D8 dimensions

       **Pick a catalog core or size your own**
   * - .. image:: https://raw.githubusercontent.com/ansys/ansys-pyetk/main/doc/source/_static/menu-winding-5.svg
          :alt: Winding table with planar layers per side and their series or parallel connections

       **Define layers and connections**
     - .. image:: https://raw.githubusercontent.com/ansys/ansys-pyetk/main/doc/source/_static/planar-transformer.svg
          :alt: Planar transformer with spiral PCB windings generated in Maxwell 3D

       **Generate the model in Maxwell**

Get started
~~~~~~~~~~~

Download the installer
----------------------

The easiest way to use the toolkit is the ready-to-run installer. Each
`release <https://github.com/ansys/ansys-pyetk/releases/latest>`_ includes:

* **Windows**: ``PyETK-Installer-Windows.exe``
* **Ubuntu 22.04**: ``PyETK-Installer-ubuntu_22_04.zip``
* **Ubuntu 24.04**: ``PyETK-Installer-ubuntu_24_04.zip``

On Windows, run the installer and launch **PyETK** from the Start menu. On Ubuntu, unzip the
archive, run ``./installer.sh`` and launch **PyETK** from the applications menu. The
`installation guide <https://etk.docs.pyansys.com/version/stable/getting_started/installation.html>`_
lists the Linux prerequisites.

Install from PyPI
-----------------

To use the toolkit from Python, install it with `uv <https://docs.astral.sh/uv/>`_ in a virtual
environment:

.. code:: bash

   uv venv
   uv pip install "ansys-pyetk[ui]"   # use "ansys-pyetk" for the backend only
   uv run python -m ansys.aedt.toolkits.electronic_transformer.run_toolkit   # desktop app

Run from source
---------------

To modify the toolkit, clone the repository and let `uv <https://docs.astral.sh/uv/>`_ create the
``.venv`` virtual environment with the development dependencies:

.. code:: bash

   git clone https://github.com/ansys/ansys-pyetk
   cd ansys-pyetk
   uv sync --group dev

Launch the desktop app from ``src/ansys/aedt/toolkits/electronic_transformer/run_toolkit.py``:

.. code:: bash

   uv run python src/ansys/aedt/toolkits/electronic_transformer/run_toolkit.py

To run the commands without ``uv run``, activate the environment first with
``source .venv/bin/activate`` on Linux or ``.venv\Scripts\activate`` on Windows.

See the `documentation <https://etk.docs.pyansys.com/>`_ for the user guide, examples and API
reference. Report bugs and request features on the `Issues <https://github.com/ansys/ansys-pyetk/issues>`_
page, or ask questions in the `Ansys Developer forum <https://discuss.ansys.com/>`_.

License
~~~~~~~
Apache-2.0 licensed. Using the toolkit requires a legally licensed copy of AEDT. See
`SECURITY.md <https://github.com/ansys/ansys-pyetk/blob/main/SECURITY.md>`_ for supported versions and how to report
vulnerabilities.

.. _transformer_builder:

**Transformer Builder** tab
===========================

In the UI's upper left corner, click the cube icon to display the **Transformer Builder** tab.

.. image:: ../_static/pyetk-toolkit-builder.svg
    :width: 800
    :alt: Transformer Builder tab

In this tab, specify transformer information:

- Core type
- Core dimensions
- Bobbin type
- Bobbin dimensions
- Winding data
- Excitation data

The backend accepts round and rectangular Litz conductors in ETK JSON. Each
Litz conductor requires ``strand_diameter`` and ``strand_number`` in addition
to its bundle dimensions and a matching material definition. Every circuit
side must contain at least one layer, and layers on a side share the same Litz
material and strand specification. Planar Litz bundles must be rectangular.
Litz files are not yet supported by the Transformer Builder interface.

Use the **Settings** pane on the left side of the **Transformer Builder** tab to specify Maxwell analysis settings:

- Number of passes
- Percentage error
- Maximum number of passes
- Frequency sweeps

"""PNG van de dwarskrachten in hetzelfde segment als plot_segment.py.

Gebruik: python plot_segment_dwarskrachten.py
Optioneel: XML-pad, --model, --output, --dpi en --uitslag.
Deelt de teken- en leesfuncties met plot_dwarskrachten.py.
"""
from plot_dwarskrachten import main

if __name__ == '__main__':
    raise SystemExit(main(segment=True))

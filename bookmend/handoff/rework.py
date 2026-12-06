"""Printable rework sheet marking the actual wetting contact zone for one guard."""

from html import escape
from xml.etree import ElementTree as ET

from bookmend.handoff.reports import _document, _table


def contact_diagram(survey, plan):
    width = survey.height + 16
    svg = ET.Element("svg", xmlns="http://www.w3.org/2000/svg",
                     width=f"{width}mm", height="62mm", viewBox=f"0 0 {width} 62")
    ET.SubElement(svg, "text", x="8", y="7",
                  attrib={"font-size": "4", "font-family": "sans-serif", "fill": "#243f37"}
                  ).text = f"{survey.name} · release {plan.target} on its own"
    ET.SubElement(svg, "rect", x="8", y="12", width=str(survey.height), height="8",
                  fill="#f1efe1", stroke="#6f8d7d", attrib={"stroke-width": ".5"})
    ET.SubElement(svg, "text", x="8", y="10.5",
                  attrib={"font-size": "3", "font-family": "sans-serif", "fill": "#526d61"}).text = "HEAD 0 mm"
    tail = ET.SubElement(svg, "text", x=str(8 + survey.height), y="10.5",
                         attrib={"font-size": "3", "font-family": "sans-serif", "fill": "#526d61",
                                 "text-anchor": "end"})
    tail.text = f"TAIL {survey.height} mm"
    first = min(touch.start for touch in plan.contacts)
    last = max(touch.end for touch in plan.contacts)
    for touch in plan.contacts:
        x = 8 + touch.start
        ET.SubElement(svg, "rect", x=str(x), y="27", width=str(touch.length), height="12",
                      fill="#a7c8b7", stroke="#345d4b", attrib={"stroke-width": ".45"})
        if touch.length >= 20:
            ET.SubElement(svg, "text", x=str(x + 1.5), y="34.5",
                          attrib={"font-size": "3.2", "font-family": "sans-serif", "fill": "#1d4439"}
                          ).text = f"{touch.start}–{touch.end} · {touch.rests_on}"
    ET.SubElement(svg, "rect", x=str(8 + first), y="25", width=str(last - first), height="16",
                  fill="none", stroke="#8b5d36", attrib={"stroke-width": ".6", "stroke-dasharray": "2 1"})
    ET.SubElement(svg, "text", x=str(8 + first), y="23.8",
                  attrib={"font-size": "3.2", "font-family": "sans-serif", "fill": "#8b5d36"}
                  ).text = f"{plan.target} · wet only inside this dashed zone"
    ET.SubElement(svg, "text", x="8", y="47",
                  attrib={"font-size": "3", "font-family": "sans-serif", "fill": "#526d61"}
                  ).text = "Every layer outside the marked zone stays bonded and dry."
    y = 55
    ET.SubElement(svg, "line", x1="8", y1=str(y), x2="28", y2=str(y),
                  stroke="#172d2c", attrib={"stroke-width": ".3"})
    for x in (8, 28):
        ET.SubElement(svg, "line", x1=str(x), y1=str(y - 1), x2=str(x), y2=str(y + 1),
                      stroke="#172d2c", attrib={"stroke-width": ".3"})
    ET.SubElement(svg, "text", x="31", y=str(y + 1),
                  attrib={"font-size": "3", "font-family": "sans-serif", "fill": "#243f37"}
                  ).text = "20 mm · print at actual size"
    return ET.tostring(svg, encoding="unicode")


def rework_sheet(fit, plan, notes):
    if not plan.passed:
        raise ValueError("The release check does not pass. No rework sheet can be issued.")
    if not fit.ready:
        raise ValueError("Resolve the trial conflicts before issuing the rework sheet.")
    retained = sorted({touch.rests_on for touch in plan.contacts})
    header = f"<p>{escape(fit.survey.name)} · {escape(notes.accession)} · {escape(notes.contact)}</p>"
    summary = (
        f"<p>Release {escape(plan.target)} · {escape(plan.leaf)} on its own. "
        f"Wet only the marked contact zone; {escape(', '.join(retained))} stay bonded.</p>"
    )
    zones = _table(
        ("Contact zone mm", "Layer touched", "Layer state"),
        [(f"{touch.start}–{touch.end}", touch.rests_on, "Retained · stays bonded")
         for touch in plan.contacts],
    )
    parts = _table(
        ("Part", "Role in this rework"),
        [(plan.target, "Guard released this rework")]
        + [(key, "Retained guard · touched only inside the marked zone")
           for key in retained if key != "lining"]
        + ([("lining", "Retained lining · stays in use")] if "lining" in retained else []),
    )
    return _document(
        f"BookMend rework sheet · {plan.target}",
        header + summary + contact_diagram(fit.survey, plan)
        + "<h2>Actual contact zone</h2>" + zones
        + "<h2>Corresponding parts</h2>" + parts
        + '<p class="sign">Bench sign-off</p>',
    )

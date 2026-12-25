"""Export links to the old XML format."""


def export_xml(links):
    rows = [f"<link>{url}</link>" for url in links]
    return "<links>" + "".join(rows) + "</links>"

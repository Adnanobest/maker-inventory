import urllib.parse

def get_supplier_link(component_name: str) -> dict:
    query = urllib.parse.quote_plus(component_name)
    return {
        "digikey": f"https://www.digikey.com/en/products/result?keywords={query}",
        "mouser": f"https://eu.mouser.com/en/c/?q={query}",
        "farnell": f"https://tr.farnell.com/search?st={query}",
        "direnc": f"https://www.direnc.net/arama?q={query}",
    }
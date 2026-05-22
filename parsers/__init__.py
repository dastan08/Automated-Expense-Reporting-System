"""
Parser registry — maps platforms to their parser classes.
To add a new platform: create a new parser file and register it here.
"""

from parsers.zomato_parser import ZomatoParser
from parsers.swiggy_parser import SwiggyParser
from parsers.instamart_parser import InstamartParser
from parsers.blinkit_parser import BlinkitParser
from parsers.zepto_parser import ZeptoParser

# Order matters: more specific parsers (Instamart) before generic ones (Swiggy)
PARSER_REGISTRY = [
    InstamartParser(),   # Must be before SwiggyParser (same sender domain)
    ZomatoParser(),
    SwiggyParser(),
    BlinkitParser(),
    ZeptoParser(),
]


def get_parser_for_email(subject: str, sender: str, body_text: str):
    """Return the first parser that can handle the given email, or None."""
    for parser in PARSER_REGISTRY:
        if parser.can_parse(subject, sender, body_text):
            return parser
    return None

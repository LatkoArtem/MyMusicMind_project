"""The only door to outside services: every request has a time limit, and in demo mode none leaves the computer."""
import requests

import demo

TIMEOUT = 30


def get(url, **kwargs):
    if demo.ENABLED:
        return demo.answer(url, **kwargs)
    return requests.get(url, timeout=TIMEOUT, **kwargs)


def post(url, **kwargs):
    if demo.ENABLED:
        return demo.answer(url, **kwargs)
    return requests.post(url, timeout=TIMEOUT, **kwargs)

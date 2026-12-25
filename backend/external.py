"""The only door to outside services: every request has a time limit."""
import requests

TIMEOUT = 30


def get(url, **kwargs):
    return requests.get(url, timeout=TIMEOUT, **kwargs)


def post(url, **kwargs):
    return requests.post(url, timeout=TIMEOUT, **kwargs)

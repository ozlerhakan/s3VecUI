import os
import threading

import boto3
import botocore.session
from botocore.config import Config
from botocore.configloader import load_config
from botocore.exceptions import ConfigNotFound

from . import config
from .errors import NoProfile

REGIONS = [
    "us-east-1",
    "us-east-2",
    "us-west-1",
    "us-west-2",
    "ca-central-1",
    "eu-central-1",
    "eu-west-1",
    "eu-west-2",
    "eu-west-3",
    "eu-north-1",
    "ap-northeast-1",
    "ap-northeast-2",
    "ap-south-1",
    "ap-southeast-1",
    "ap-southeast-2",
    "sa-east-1",
]

CFG = Config(read_timeout=30, retries={"mode": "standard", "max_attempts": 3})

_clients = {}
_lock = threading.Lock()


def profiles():
    path = os.path.expanduser(botocore.session.Session().get_config_variable("config_file"))
    try:
        return [p for p in load_config(path)["profiles"] if p != "default"]
    except ConfigNotFound:
        return []


def client(profile, region, service="s3vectors"):
    key = (profile or None, region, service)
    with _lock:
        if key not in _clients:
            session = boto3.Session(profile_name=profile or None)
            _clients[key] = session.client(service, region_name=region, config=CFG)
        return _clients[key]


def conn(request):
    profile = request.session.get("profile") or None
    return profile, request.session.get("region") or config.DEFAULT_REGION


def s3v(request):
    profile, region = conn(request)
    if profile not in profiles():
        raise NoProfile()
    return client(profile, region)

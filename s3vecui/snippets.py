import json
import re
import shlex

import botocore.session
from botocore import xform_name

MODEL = botocore.session.get_session().get_service_model("s3vectors")
OPS = sorted(MODEL.operation_names)

LARGE = 1500


def kebab(name):
    return re.sub(r"(?<!^)(?=[A-Z])", "-", name).lower()


def _py(v, ind=0):
    pad = "    " * ind
    if isinstance(v, dict):
        if not v:
            return "{}"
        items = [f"{pad}    {json.dumps(k)}: {_py(x, ind + 1)}," for k, x in v.items()]
        return "{\n" + "\n".join(items) + f"\n{pad}}}"
    if isinstance(v, list):
        if not v:
            return "[]"
        if all(isinstance(x, int | float) and not isinstance(x, bool) for x in v):
            return "[" + ", ".join(repr(x) for x in v) + "]"
        items = [f"{pad}    {_py(x, ind + 1)}," for x in v]
        return "[\n" + "\n".join(items) + f"\n{pad}]"
    if isinstance(v, str):
        return json.dumps(v)
    return repr(v)


def python(op, kwargs, profile, region):
    sess = f"boto3.Session(profile_name={json.dumps(profile)})" if profile else "boto3.Session()"
    call = f"client.{xform_name(op)}("
    if kwargs:
        call += "\n" + "\n".join(f"    {k}={_py(v, 1)}," for k, v in kwargs.items()) + "\n"
    call += ")"
    return (
        "import boto3\n\n"
        f"session = {sess}\n"
        f'client = session.client("s3vectors", region_name={json.dumps(region)})\n\n'
        f"response = {call}\n"
        "print(response)\n"
    )


def _cli_arg(k, v):
    flag = "--" + kebab(k)
    if isinstance(v, bool):
        return flag if v else "--no-" + kebab(k)
    if isinstance(v, int | float):
        return f"{flag} {v}"
    if isinstance(v, str):
        return f"{flag} {shlex.quote(v)}"
    return f"{flag} {shlex.quote(json.dumps(v))}"


def cli(op, kwargs, profile, region):
    head = f"aws s3vectors {kebab(op)}"
    opts = [f"--region {region}"]
    if profile:
        opts.append(f"--profile {profile}")
    body = json.dumps(kwargs)
    if len(body) > LARGE:
        opts.append("--cli-input-json file://input.json")
        cmd = head + " \\\n  " + " \\\n  ".join(opts)
        return cmd + "\n\n# input.json\n" + json.dumps(kwargs, indent=2)
    opts += [_cli_arg(k, v) for k, v in kwargs.items()]
    return head + " \\\n  " + " \\\n  ".join(opts)


def build_snippet(op, kwargs, profile, region):
    assert op in OPS, op
    return {
        "op": op,
        "python": python(op, kwargs, profile, region),
        "cli": cli(op, kwargs, profile, region),
        "params": json.dumps(kwargs),
    }

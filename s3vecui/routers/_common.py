from .. import aws
from ..errors import UserError
from ..snippets import build_snippet


def snippet(request, op, kwargs):
    return build_snippet(op, kwargs, *aws.conn(request))


def parse_tags(text):
    tags = {}
    for n, line in enumerate((text or "").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        if "=" not in line:
            raise UserError(f"Tag line {n}: expected key=value")
        k, v = line.split("=", 1)
        tags[k.strip()] = v.strip()
    return tags


def encryption(sse, kms_key_arn):
    if not sse:
        return None
    enc = {"sseType": sse}
    if sse == "aws:kms":
        if not kms_key_arn.strip():
            raise UserError("KMS key ARN is required for aws:kms encryption")
        enc["kmsKeyArn"] = kms_key_arn.strip()
    return enc

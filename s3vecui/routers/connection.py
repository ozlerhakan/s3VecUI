from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse

from .. import aws, config
from ..deps import csrf_check, require_user
from ..errors import UserError
from ..main import fragment

router = APIRouter(dependencies=[Depends(require_user), Depends(csrf_check)])


def _modal(request, profile, region, result=None):
    return fragment(
        request,
        "connection/modal.html",
        profiles=aws.profiles(),
        regions=aws.REGIONS,
        sel_profile=profile or "",
        sel_region=region,
        result=result,
    )


@router.get("/connection")
def show(request: Request):
    profile, region = aws.conn(request)
    return _modal(request, profile, region)


@router.post("/connection")
def save(
    request: Request,
    profile: str = Form(""),
    region: str = Form(""),
    action: str = Form("save"),
):
    profile = profile.strip()
    if profile not in aws.profiles():
        raise UserError(f"Unknown profile '{profile}'. Pick a profile from ~/.aws/config.")
    region = region.strip() or config.DEFAULT_REGION
    if action == "test":
        try:
            ident = aws.client(profile, region, "sts").get_caller_identity()
            aws.client(profile, region).list_vector_buckets(maxResults=1)
            result = {"ok": True, "account": ident["Account"], "arn": ident["Arn"]}
        except ClientError as e:
            err = e.response.get("Error", {})
            result = {"ok": False, "error": f"{err.get('Code')}: {err.get('Message')}"}
        except BotoCoreError as e:
            result = {"ok": False, "error": str(e)}
        return _modal(request, profile, region, result)
    request.session["profile"] = profile
    request.session["region"] = region
    return HTMLResponse("", headers={"HX-Refresh": "true"})

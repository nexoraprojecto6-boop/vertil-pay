from fastapi import APIRouter, Depends, Request, status

from app.api.deps import AuthContext, client_ip, get_auth
from app.api.services_di import auth_service
from app.schemas.auth import (ChangePasswordIn, ForgotPasswordIn, LoginIn, MfaCodeIn, MfaSetupOut, RefreshIn,
                              RegisterIn, ResetPasswordIn, TokenOut, VerifyEmailIn)
from app.schemas.common import Message
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_202_ACCEPTED, response_model=Message)
def register(body: RegisterIn, request: Request, svc: AuthService = Depends(auth_service)):
    svc.register(email=body.email, password=body.password, full_name=body.full_name, phone=body.phone,
                 country=body.country, ip=client_ip(request))
    return Message(message="Se os dados forem válidos, enviámos instruções para o email indicado.")


@router.post("/verify-email", response_model=Message)
def verify_email(body: VerifyEmailIn, request: Request, svc: AuthService = Depends(auth_service)):
    svc.verify_email(body.token, client_ip(request))
    return Message(message="Email confirmado.")


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, svc: AuthService = Depends(auth_service)):
    return svc.login(email=body.email, password=body.password, mfa_code=body.mfa_code, ip=client_ip(request),
                     user_agent=request.headers.get("user-agent"))


@router.post("/refresh", response_model=TokenOut)
def refresh(body: RefreshIn, request: Request, svc: AuthService = Depends(auth_service)):
    return svc.refresh(body.refresh_token, client_ip(request), request.headers.get("user-agent"))


@router.post("/logout", response_model=Message)
def logout(request: Request, ctx: AuthContext = Depends(get_auth), svc: AuthService = Depends(auth_service)):
    svc.logout(ctx.user, ctx.session.id, client_ip(request))
    return Message(message="Sessão terminada.")


@router.post("/password/forgot", status_code=status.HTTP_202_ACCEPTED, response_model=Message)
def forgot(body: ForgotPasswordIn, request: Request, svc: AuthService = Depends(auth_service)):
    svc.forgot_password(body.email, client_ip(request))
    return Message(message="Se o email existir, enviámos instruções de recuperação.")


@router.post("/password/reset", response_model=Message)
def reset(body: ResetPasswordIn, request: Request, svc: AuthService = Depends(auth_service)):
    svc.reset_password(body.token, body.new_password, client_ip(request))
    return Message(message="Palavra-passe alterada.")


@router.post("/password/change", response_model=Message)
def change(body: ChangePasswordIn, request: Request, ctx: AuthContext = Depends(get_auth),
           svc: AuthService = Depends(auth_service)):
    svc.change_password(ctx.user, body.current_password, body.new_password, ctx.session.id, client_ip(request))
    return Message(message="Palavra-passe alterada.")


@router.post("/mfa/setup", response_model=MfaSetupOut)
def mfa_setup(ctx: AuthContext = Depends(get_auth), svc: AuthService = Depends(auth_service)):
    secret, uri = svc.mfa_setup(ctx.user)
    return MfaSetupOut(secret=secret, otpauth_uri=uri)


@router.post("/mfa/enable", response_model=Message)
def mfa_enable(body: MfaCodeIn, request: Request, ctx: AuthContext = Depends(get_auth),
               svc: AuthService = Depends(auth_service)):
    svc.mfa_enable(ctx.user, body.code, client_ip(request))
    return Message(message="MFA ativado.")

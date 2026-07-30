"""OAuth routes for GitHub login and repo fetching."""

import logging
import secrets
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/oauth", tags=["OAuth"])


@router.get("/github/login")
def github_login() -> RedirectResponse:
    """Redirect to GitHub's OAuth authorize page."""
    if not settings.GITHUB_CLIENT_ID:
        raise HTTPException(status_code=500, detail="GitHub OAuth not configured.")
    
    redirect_uri = "http://localhost:8000/api/v1/oauth/github/callback"
    url = (
        f"https://github.com/login/oauth/authorize"
        f"?client_id={settings.GITHUB_CLIENT_ID}"
        f"&redirect_uri={redirect_uri}"
        f"&scope=repo user:email"
    )
    return RedirectResponse(url)


@router.get("/github/callback")
async def github_callback(code: str, db: Session = Depends(get_db)) -> RedirectResponse:
    """Handle GitHub OAuth callback, create/update user, return JWT via redirect."""
    if not settings.GITHUB_CLIENT_ID or not settings.GITHUB_CLIENT_SECRET:
        raise HTTPException(status_code=500, detail="GitHub OAuth not configured.")
    
    async with httpx.AsyncClient() as client:
                                        
        token_res = await client.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={
                "client_id": settings.GITHUB_CLIENT_ID,
                "client_secret": settings.GITHUB_CLIENT_SECRET,
                "code": code,
                "redirect_uri": "http://localhost:8000/api/v1/oauth/github/callback",
            },
        )
        if token_res.status_code != 200:
            raise HTTPException(status_code=400, detail="Failed to retrieve GitHub token.")
        
        token_data = token_res.json()
        access_token = token_data.get("access_token")
        if not access_token:
            raise HTTPException(status_code=400, detail="No access token in GitHub response.")
        
                       
        user_res = await client.get(
            "https://api.github.com/user",
            headers={"Authorization": f"Bearer {access_token}"}
        )
        if user_res.status_code != 200:
             raise HTTPException(status_code=400, detail="Failed to retrieve GitHub user.")
        user_info = user_res.json()
        
                        
        emails_res = await client.get(
            "https://api.github.com/user/emails",
            headers={"Authorization": f"Bearer {access_token}"}
        )
        if emails_res.status_code != 200:
             raise HTTPException(status_code=400, detail="Failed to retrieve GitHub emails.")
             
        emails = emails_res.json()
        primary_email = next((e["email"] for e in emails if e.get("primary")), None)
        
        if not primary_email:
                                                 
            primary_email = emails[0]["email"] if emails else None
            
        if not primary_email:
            raise HTTPException(status_code=400, detail="Could not determine primary email from GitHub.")
            
                                 
    user = db.query(User).filter(User.email == primary_email).first()
    if user:
        user.github_access_token = access_token
    else:
        name = user_info.get("name") or user_info.get("login") or "GitHub User"
        random_password = secrets.token_urlsafe(32)
        user = User(
            email=primary_email,
            full_name=name,
            hashed_password=hash_password(random_password),
            github_access_token=access_token,
        )
        db.add(user)
    
    db.commit()
    db.refresh(user)
    
                                           
    jwt_token = create_access_token(subject=user.id)
                                                       
    frontend_url = settings.CORS_ORIGINS.strip()
    if frontend_url.endswith("/"):
        frontend_url = frontend_url[:-1]
        
    frontend_redirect_url = f"{frontend_url}/oauth/callback?token={jwt_token}"
    return RedirectResponse(frontend_redirect_url)


@router.get("/github/repos")
async def get_github_repos(current_user: User = Depends(get_current_user)) -> list[dict[str, Any]]:
    """Fetch the user's repositories from GitHub."""
    if not current_user.github_access_token:
        raise HTTPException(status_code=400, detail="User is not connected to GitHub.")
        
    async with httpx.AsyncClient() as client:
        res = await client.get(
            "https://api.github.com/user/repos",
            headers={
                "Authorization": f"Bearer {current_user.github_access_token}",
                "Accept": "application/vnd.github.v3+json"
            },
            params={
                "sort": "updated",
                "per_page": 100,
                "affiliation": "owner,collaborator,organization_member"
            }
        )
        
        if res.status_code == 401:
            raise HTTPException(status_code=401, detail="GitHub token expired or revoked.")
        elif res.status_code != 200:
            raise HTTPException(status_code=500, detail="Failed to fetch repositories from GitHub.")
            
                                                  
        repos = res.json()
        simplified = []
        for r in repos:
            simplified.append({
                "id": r["id"],
                "name": r["name"],
                "full_name": r["full_name"],
                "private": r["private"],
                "html_url": r["html_url"],
                "clone_url": r["clone_url"],
                "language": r["language"],
                "updated_at": r["updated_at"]
            })
            
        return simplified

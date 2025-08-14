from supabase import create_client, Client
from app.config import settings

def get_supabase() -> Client:
    """Create and return Supabase client"""
    supabase: Client = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)
    return supabase

# Global client instance
supabase_client = get_supabase()

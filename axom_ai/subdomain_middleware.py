"""
SubdomainMiddleware — routes admin.axomai.co.in and user.axomai.co.in to
the /axomai-admin/ and /axomai-user/ apps automatically, so those subdomains
can be visited at "/" instead of a nested path.

Local development:
- Access at path prefixes directly: http://127.0.0.1:8000/axomai-admin/
  and /axomai-user/.
- Or add hosts-file entries:
     127.0.0.1 admin.aiaxom.local
     127.0.0.1 user.aiaxom.local
  and visit http://admin.aiaxom.local:8000/.

Production (Cloudflare + Nginx):
- Point admin.axomai.co.in and user.axomai.co.in at the origin.
- This middleware rewrites the incoming path so the same gunicorn serves
  both panels from "/" on their respective subdomains.
"""

from django.utils.deprecation import MiddlewareMixin

ADMIN_HOSTS = {'admin.axomai.co.in', 'admin.axomai.co.in', 'admin.aiaxom.local'}
USER_HOSTS = {'user.axomai.co.in', 'user.axomai.co.in', 'user.aiaxom.local'}
CONTENT_HOSTS = {'content.axomai.co.in', 'content.axomai.co.in', 'content.aiaxom.local'}
CHAT_HOSTS = {'chat.axomai.co.in', 'chat.axomai.co.in', 'chat.aiaxom.local'}
LANDING_HOSTS = {'axomai.co.in', 'www.axomai.co.in', 'axomai.co.in', 'www.axomai.co.in'}
RESTRICTED_HOST_GROUPS = {
    'admin': ADMIN_HOSTS,
    'content': CONTENT_HOSTS,
}

# App routes that must go to the chat app, never to the landing page.
# When someone hits axomai.co.in/tools (etc.) redirect to chat subdomain.
CHAT_APP_PREFIXES = (
    '/tools', '/upgrade', '/subscription',
)


class SubdomainMiddleware(MiddlewareMixin):
    def process_request(self, request):
        from django.http import HttpResponsePermanentRedirect

        host = request.get_host().split(':')[0].lower()
        path = request.path_info

        # Never rewrite static or media asset requests on any subdomain
        if path.startswith('/media/') or path.startswith('/static/'):
            return None

        # Never rewrite robots.txt or sitemap.xml on any subdomain (served by global views)
        if path in ('/robots.txt', '/sitemap.xml', '/sitemap-pages.xml', '/sitemap-blog.xml', '/sitemap-tools.xml'):
            return None

        # admin.axomai.co.in  →  /axomai-admin/*
        # /admin-panel and /api/ paths are served directly (no rewrite).
        if host in ADMIN_HOSTS and not path.startswith('/axomai-admin'):
            if path.startswith('/admin-panel') or path.startswith('/api/'):
                return None
            request.path_info = '/axomai-admin' + path
            request.path = request.path_info
            return None

        # user.axomai.co.in  →  /axomai-user/*
        if host in USER_HOSTS:
            if path.startswith('/api/'):
                return None
            if path.startswith('/axomai-user'):
                # Clean URL redirect: strip internal /axomai-user prefix so the user never sees it in the browser
                clean_path = path[len('/axomai-user'):]
                if not clean_path.startswith('/'):
                    clean_path = '/' + clean_path
                qs = ('?' + request.META['QUERY_STRING']) if request.META.get('QUERY_STRING') else ''
                return HttpResponsePermanentRedirect(f'{clean_path}{qs}')
            
            request.path_info = '/axomai-user' + path
            request.path = request.path_info
            return None

        # content.axomai.co.in  →  /axomai-content/*
        if host in CONTENT_HOSTS:
            if path.startswith('/blog'):
                return HttpResponsePermanentRedirect(f'https://axomai.co.in{path}')
            if not path.startswith('/axomai-content'):
                request.path_info = '/axomai-content' + path
                request.path = request.path_info
                return None

        # chat.axomai.co.in  →  existing app routes at /, no rewrite needed.
        if host in CHAT_HOSTS:
            return None

        # Bare domain (axomai.co.in / www) — landing site only.
        # App-flavoured paths get 301-redirected to the chat subdomain so
        # old links (/tools, /upgrade, /api/...) keep working.
        if host in LANDING_HOSTS:
            for pref in CHAT_APP_PREFIXES:
                if path == pref or path.startswith(pref + '/') or path.startswith(pref):
                    qs = ('?' + request.META['QUERY_STRING']) if request.META.get('QUERY_STRING') else ''
                    return HttpResponsePermanentRedirect(f'https://chat.axomai.co.in{path}{qs}')

        return None


class SubdomainPermissionMiddleware(MiddlewareMixin):
    """Deny access to restricted subdomains unless the user has the matching permission."""

    def process_view(self, request, view_func, view_args, view_kwargs):
        from django.http import HttpResponseForbidden

        host = request.get_host().split(':')[0].lower()
        path = request.path_info

        if path.startswith('/static/') or path.startswith('/media/'):
            return None

        perm_field = None
        if host in ADMIN_HOSTS:
            if path.startswith('/axomai-admin/login') or path == '/axomai-admin/login/':
                return None
            perm_field = 'admin_access'
        elif host in CONTENT_HOSTS:
            if path.startswith('/axomai-content/login') or path == '/axomai-content/login/':
                return None
            perm_field = 'content_access'

        if perm_field is None:
            return None

        user = request.user
        if not user.is_authenticated:
            return None

        if user.is_superuser:
            return None

        from superadmin.models import SubdomainPermission
        try:
            sp = SubdomainPermission.objects.get(user=user)
            if getattr(sp, perm_field, False):
                return None
        except SubdomainPermission.DoesNotExist:
            pass

        return HttpResponseForbidden(
            '<h2>Access Denied</h2>'
            '<p>You do not have permission to access this subdomain. '
            'Contact your administrator.</p>'
        )

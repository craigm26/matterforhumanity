/**
 * Canonical edge redirector for Matter for Humanity custom domains.
 *
 * - www.matterforhumanity.org -> 301 https://matterforhumanity.org<path><search>
 * - matterforhumanity.com     -> 301 https://matterforhumanity.org<path><search>
 * - www.matterforhumanity.com -> 301 https://matterforhumanity.org<path><search>
 * - submit.matterforhumanity.org -> 302 https://submit.craigmerry.com<path><search>
 *   (temporary 302 so GitHub OAuth stays intact on submit.craigmerry.com until
 *    the GitHub OAuth App callback URL is migrated to submit.matterforhumanity.org)
 */

const CANONICAL_ORIGIN = 'https://matterforhumanity.org';
const DROPBOX_ORIGIN = 'https://submit.craigmerry.com';

export function buildRedirectResponse(requestUrl) {
  const url = new URL(requestUrl);
  const host = url.hostname.toLowerCase();

  if (host === 'submit.matterforhumanity.org') {
    const target = `${DROPBOX_ORIGIN}${url.pathname}${url.search}`;
    return new Response(null, {
      status: 302,
      headers: {
        Location: target,
        'Cache-Control': 'no-store',
        'X-Content-Type-Options': 'nosniff',
      },
    });
  }

  const target = `${CANONICAL_ORIGIN}${url.pathname}${url.search}`;
  return new Response(null, {
    status: 301,
    headers: {
      Location: target,
      'Cache-Control': 'public, max-age=3600',
      'Strict-Transport-Security': 'max-age=31536000; includeSubDomains',
      'X-Content-Type-Options': 'nosniff',
    },
  });
}

export default {
  fetch(request) {
    return buildRedirectResponse(request.url);
  },
};

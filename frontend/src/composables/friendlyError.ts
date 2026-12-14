const messages: Record<string, string> = {
  load_failed: "We couldn't load this right now.",
  upload_failed: "The upload didn't go through. Please try again.",
  search_failed: "Search isn't responding right now.",
  similar_failed: "We couldn't find similar images right now.",
  only_image_files: 'Only PNG, JPEG or WebP images can be uploaded.',
  unsupported_type: 'Only PNG, JPEG or WebP images can be uploaded.',
  file_too_large: 'That file is over 50 MB. Choose a smaller one.',
  too_large: 'That file is over 50 MB. Choose a smaller one.',
  account_disabled: 'This account has been disabled. Ask an administrator to enable it.',
  invalid_credentials: 'Wrong email or password.',
  login_failed: "We couldn't sign you in. Please try again.",
  invalid_google_token: "Google couldn't confirm your sign-in. Please try again.",
  email_not_verified: 'Verify your email address with Google first, then try again.',
  google_unavailable: "Can't reach Google right now. Please try again.",
  'Network Error': "Can't reach the server. Check your connection and try again.",
}

export function friendlyError(code: string | null | undefined, fallback = 'Something went wrong. Please try again.') {
  if (!code) return fallback
  return messages[code] ?? fallback
}

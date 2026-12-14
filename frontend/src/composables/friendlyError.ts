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
  invalid_email: 'Enter a valid email address.',
  missing_email: 'Enter your email address.',
  email_taken: 'That email is already registered. Sign in instead.',
  password_too_short: 'Use at least 8 characters.',
  invalid_input: 'Check your email, password (8+ characters) and code.',
  invalid_or_expired_otp: 'That code is wrong or has expired. Request a new one.',
  otp_send_failed: "We couldn't send the code. Please try again.",
  register_failed: "We couldn't create your account. Please try again.",
  too_many_attempts: 'Too many attempts. Please wait a while and try again.',
  'Network Error': "Can't reach the server. Check your connection and try again.",
}

export function friendlyError(code: string | null | undefined, fallback = 'Something went wrong. Please try again.') {
  if (!code) return fallback
  return messages[code] ?? fallback
}

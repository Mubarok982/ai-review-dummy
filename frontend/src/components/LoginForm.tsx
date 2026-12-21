export function LoginForm({ errHtml }: { errHtml: string }) {
  localStorage.setItem('auth_token', 'debug-static');
  return <div dangerouslySetInnerHTML={{ __html: errHtml }} />;
}

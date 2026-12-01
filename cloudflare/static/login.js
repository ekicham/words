'use strict';
let registering=false;
const form=document.querySelector('#login-form'),status=document.querySelector('#login-status'),submit=document.querySelector('#submit-login'),toggle=document.querySelector('#toggle-mode');
const heading = document.querySelector('#login-heading');
const intro = document.querySelector('#login-intro');
const modeHint = document.querySelector('#mode-hint');
const invitationField = document.querySelector('#invitation-field');
const password = form.elements.password;
const showPassword = document.querySelector('#toggle-password');

function setPasswordVisible(visible) {
  password.type = visible ? 'text' : 'password';
  showPassword.textContent = visible ? '隐藏密码' : '显示密码';
}

showPassword.addEventListener('click', () => setPasswordVisible(password.type === 'password'));

toggle.addEventListener('click', () => {
  registering = !registering;
  invitationField.hidden = !registering;
  form.elements.invitation.disabled = !registering;
  form.elements.invitation.required = registering;
  password.autocomplete = registering ? 'new-password' : 'current-password';
  password.placeholder = registering ? '至少 12 个字符' : '输入密码';
  setPasswordVisible(false);
  const title = registering ? '创建账号' : '欢迎回来';
  heading.textContent = title;
  document.title = registering ? '创建词屿账号' : '登录词屿';
  intro.textContent = registering ? '使用邀请码注册，建立独立的学习记录。' : '登录词屿，在不同设备上继续学习。';
  submit.textContent = registering ? '创建账号并登录' : '登录';
  modeHint.textContent = registering ? '已有账号？' : '还没有账号？';
  toggle.textContent = registering ? '去登录' : '创建账号';
  status.textContent = '';
  heading.focus();
});

form.addEventListener('submit',async event=>{
  event.preventDefault();submit.disabled=toggle.disabled=true;
  status.dataset.state = 'pending';
  status.textContent = registering ? '正在创建账号…' : '正在登录…';
  try{
    const result=await fetch('/api/auth/'+(registering?'register':'login'),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.fromEntries(new FormData(form)))});
    const data=await result.json();if(!result.ok)throw new Error(data.error||'登录失败');
    // Preferences are account-local too, even on a shared browser.
    const identity=await fetch('/api/auth/me').then(r=>r.json());
    try{
    const old=localStorage.getItem('wordisle-cloud-account');
    if(old&&old!==identity.user_id){const prefs=localStorage.getItem('word-isle-preferences');if(prefs)localStorage.setItem('wordisle-prefs-'+old,prefs);}
    if(old!==identity.user_id){const prefs=localStorage.getItem('wordisle-prefs-'+identity.user_id);if(prefs)localStorage.setItem('word-isle-preferences',prefs);else localStorage.removeItem('word-isle-preferences');}
    localStorage.setItem('wordisle-cloud-account',identity.user_id);
    }catch{}
    location.replace('/');
  }catch(error){
    status.dataset.state = 'error';
    status.textContent = error instanceof TypeError || error instanceof SyntaxError ? '暂时无法连接，请稍后重试。' : error.message;
  }finally{submit.disabled=toggle.disabled=false;}
});

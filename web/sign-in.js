const form=document.getElementById('owner-login');
const message=document.getElementById('login-status');
form.addEventListener('submit',async event=>{
  event.preventDefault();
  const button=document.getElementById('submit');button.disabled=true;message.textContent='Checking owner access';
  try{
    const response=await fetch('/zapi/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:form.username.value,password:form.password.value})});
    const result=await response.json();
    if(!response.ok)throw Error(result.error||'Sign in failed. Try again.');
    const access=await fetch('/operations/api/status');
    if(access.status===403)throw Error('This account is signed in but does not have owner access. Use your owner account.');
    if(access.status===401)throw Error('The session could not be verified. Please sign in again.');
    if(!access.ok)throw Error('Signed in. The operations service is unavailable; please try again shortly.');
    location.assign('/operations/');
  }catch(error){message.textContent=error.message;}
  finally{form.password.value='';button.disabled=false;}
});

'use strict';

(() => {
  const profileButton = document.createElement('button');
  profileButton.type = 'button';
  profileButton.className = 'cloud-profile';
  profileButton.setAttribute('aria-haspopup', 'dialog');
  profileButton.innerHTML = '<span class="avatar" aria-hidden="true">W</span><span class="cloud-profile-name">个人资料</span>';
  const profileName = profileButton.querySelector('.cloud-profile-name');
  $('.topbar-right .avatar').replaceWith(profileButton);

  const rankingButton = document.createElement('button');
  rankingButton.type = 'button';
  rankingButton.className = 'cloud-ranking-link';
  rankingButton.dataset.nav = 'ranking';
  rankingButton.innerHTML = '<span aria-hidden="true">★</span> 积分排行榜';
  $('[data-nav="history"]').after(rankingButton);
  rankingButton.addEventListener('click', () => navigate('ranking'));

  document.body.insertAdjacentHTML('beforeend', `
    <dialog id="cloud-profile-dialog" class="cloud-account-dialog" aria-labelledby="cloud-profile-title">
      <h2 id="cloud-profile-title">个人资料</h2>
      <form id="cloud-profile-form">
        <label for="cloud-display-name">显示姓名</label>
        <input id="cloud-display-name" name="display_name" maxlength="24" autocomplete="off"
          placeholder="输入姓名或昵称" aria-describedby="cloud-profile-note">
        <p id="cloud-profile-note">填写的名字会显示在积分排行榜上。留空时，榜单会使用匿名代号。</p>
        <p class="cloud-account-status" id="cloud-profile-status" role="status"></p>
        <div class="button-row">
          <button class="primary" type="submit" id="cloud-profile-save">保存姓名</button>
          <button class="secondary" type="button" data-close-account>取消</button>
        </div>
      </form>
    </dialog>
  `);

  const profileDialog = $('#cloud-profile-dialog');
  const nameInput = $('#cloud-display-name');
  const profileStatus = $('#cloud-profile-status');
  const save = $('#cloud-profile-save');
  let profile;

  function showProfile(next) {
    profile = next;
    profileName.textContent = profile.display_name;
    profileName.dataset.displayName = profile.display_name;
    const preview = $('#cloud-colorful-name-preview');
    if (preview) preview.textContent = profile.display_name;
    syncColorfulName();
    $('.cloud-profile .avatar').textContent = Array.from(profile.display_name)[0].toUpperCase();
    profileButton.title = '个人资料：' + profile.display_name;
  }

  const initialProfile = api('/api/auth/me').then(showProfile, () => {});
  profileButton.addEventListener('click', async () => {
    profileStatus.textContent = '';
    nameInput.value = profile?.public_name || '';
    profileDialog.showModal();
    if (profile) return;
    nameInput.disabled = save.disabled = true;
    profileStatus.textContent = '正在加载资料…';
    try {
      await initialProfile;
      if (!profile) showProfile(await api('/api/auth/me'));
      nameInput.value = profile.public_name;
      profileStatus.textContent = '';
      if (profileDialog.open) nameInput.focus();
    } catch (error) {
      profileStatus.textContent = error.message;
    } finally {
      nameInput.disabled = save.disabled = false;
    }
  });

  $('#cloud-profile-form').addEventListener('submit', async event => {
    event.preventDefault();
    save.disabled = true;
    profileStatus.textContent = '正在保存…';
    try {
      showProfile(await api('/api/auth/me', {display_name: nameInput.value}));
      profileDialog.close();
      toast('姓名已保存');
    } catch (error) {
      profileStatus.textContent = error.message;
    } finally {
      save.disabled = false;
    }
  });

  document.querySelectorAll('[data-close-account]').forEach(button => {
    button.addEventListener('click', () => button.closest('dialog').close());
  });
})();

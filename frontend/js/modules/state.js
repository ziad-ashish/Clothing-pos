/**
 * حالة التطبيق المركزية
 */

const _state = {
  user: null,       // { id, username, full_name, role }
  token: null,
  currentPage: "pos",
  settings: {},     // public settings cache
  ownerUsername: null,
};

export const state = {
  get user()         { return _state.user; },
  get token()        { return _state.token; },
  get currentPage()  { return _state.currentPage; },
  get settings()     { return _state.settings; },
  get ownerUsername(){ return _state.ownerUsername; },
  get isOwner()      { return _state.user?.role === "owner"; },

  setUser(user, token) {
    _state.user = user;
    _state.token = token;
    if (token) localStorage.setItem("pos_token", token);
    if (user)  localStorage.setItem("pos_user", JSON.stringify(user));
  },

  loadFromStorage() {
    const token = localStorage.getItem("pos_token");
    const user  = localStorage.getItem("pos_user");
    if (token && user) {
      _state.token = token;
      _state.user  = JSON.parse(user);
      return true;
    }
    return false;
  },

  logout() {
    _state.user  = null;
    _state.token = null;
    localStorage.removeItem("pos_token");
    localStorage.removeItem("pos_user");
  },

  setPage(page) { _state.currentPage = page; },

  setSettings(s) { _state.settings = s; },

  setOwnerUsername(u) { _state.ownerUsername = u; },

  /** قيمة إعداد محلي للـ station (localStorage) */
  stationGet(key) { return localStorage.getItem(`station_${key}`) || ""; },
  stationSet(key, value) { localStorage.setItem(`station_${key}`, value); },
};

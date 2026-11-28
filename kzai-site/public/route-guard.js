// The build prerenders each static route into #root (data-route). Any
// other path is served the same file as the SPA fallback: drop the markup
// made for another route so it never flashes before the app renders.
;(function (root) {
  var path = location.pathname.replace(/\/+$/, '') || '/'
  if (root.dataset.route !== path) root.textContent = ''
})(document.getElementById('root'))

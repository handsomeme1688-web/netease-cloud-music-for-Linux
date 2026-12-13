const preview = document.querySelector('dialog')
const image = document.querySelector('.screenshot')
if (preview.showModal) {
  image.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return
    event.preventDefault()
    preview.querySelector('img').src = image.href
    preview.showModal()
  })
  preview.addEventListener('click', event => {
    if (event.target === preview || event.target.closest('button')) preview.close()
  })
}

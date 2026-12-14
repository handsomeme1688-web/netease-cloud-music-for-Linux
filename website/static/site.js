const preview = document.querySelector('dialog')
if (preview.showModal) {
  const image = preview.querySelector('img')
  document.querySelectorAll('.screenshot, .preview-link').forEach(link => {
    link.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return
      event.preventDefault()
      image.alt = link.querySelector('img')?.alt || link.getAttribute('aria-label')
      image.src = link.href
      preview.showModal()
    })
  })
  preview.addEventListener('click', event => {
    if (event.target === preview || event.target.closest('button')) preview.close()
  })
}

const english = document.documentElement.lang === 'en'
for (const button of document.querySelectorAll('.code button')) {
  button.hidden = false
  const code = button.closest('.code').querySelector('code')
  const label = button.querySelector('span')
  const idle = label.textContent
  let timer
  button.addEventListener('click', async () => {
    clearTimeout(timer)
    try {
      await navigator.clipboard.writeText(code.textContent)
      label.textContent = english ? 'Copied' : '已复制'
    } catch {
      const selection = window.getSelection()
      selection.selectAllChildren(code)
      label.textContent = english ? 'Selected · Copy manually' : '已选中，请手动复制'
    }
    timer = setTimeout(() => { label.textContent = idle }, 3000)
  })
}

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

document.querySelector('a[href="#install"].button').addEventListener('click', () => {
  document.querySelector('#apt').open = true
})

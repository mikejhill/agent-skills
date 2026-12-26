// Filesync: a small page that uploads changed files to the server.

const files = [
  { name: "report.pdf", changed: true },
  { name: "notes.md", changed: true },
  { name: "photo.jpg", changed: false },
];

// Pretend upload; resolves after a short delay.
function upload(file) {
  return new Promise((resolve) => setTimeout(() => resolve(file.name), 300));
}

function renderSyncPanel(root) {
  // TODO: search box, sync button with tooltip, progress heading, result line.
}

renderSyncPanel(document.getElementById("app"));

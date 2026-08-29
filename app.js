const grid = document.querySelector("#project-grid");
const count = document.querySelector("#project-count");

const escapeHtml = (value) => String(value).replace(/[&<>'"]/g, char => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;"
})[char]);

async function init() {
  try {
    const response = await fetch("/api/projects", { cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const { projects } = await response.json();
    count.textContent = `${String(projects.length).padStart(2, "0")} PROJECTS`;
    grid.innerHTML = projects.map((project, index) => `
      <a class="project-card ${escapeHtml(project.accent || "violet")}" href="${escapeHtml(project.url)}" style="--delay:${index * 80}ms">
        <div class="card-top"><span class="index">${String(index + 1).padStart(2, "0")}</span><span class="arrow">↗</span></div>
        <div class="model-icon" aria-hidden="true"><span></span><span></span><span></span><span></span></div>
        <div class="card-copy">
          <p class="subtitle">${escapeHtml(project.subtitle || "MODEL ANALYSIS")}</p>
          <h3>${escapeHtml(project.name)}</h3>
          <p class="description">${escapeHtml(project.description || "打开模型分析项目。")}</p>
        </div>
        <div class="tags">${(project.tags || []).map(tag => `<span>${escapeHtml(tag)}</span>`).join("")}</div>
        <div class="open-label">进入工作台 <span>→</span></div>
      </a>`).join("");
  } catch (error) {
    grid.innerHTML = `<div class="loading error">无法读取项目配置：${escapeHtml(error.message)}</div>`;
  }
}

init();

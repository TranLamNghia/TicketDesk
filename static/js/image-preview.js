// Image previews (no fetch, browser only):
//  1. <input type="file" data-preview="LIST_ID" [data-preview-error="ERROR_ID"]>
//     shows thumbnails of the chosen images before upload, lets the user
//     remove one, and keeps adding when the user picks files again.
//  2. Any link with data-lightbox="caption" opens its href in a full-size
//     preview instead of a new tab (Ctrl/Cmd+click still opens a new tab).
(() => {
    const ALLOWED_TYPES = ["image/png", "image/jpeg"];
    const MAX_SIZE = 5 * 1024 * 1024; // 5MB, same as the server

    // ---------- Lightbox ----------
    let lightbox;

    function getLightbox() {
        if (lightbox) return lightbox;
        lightbox = document.createElement("div");
        lightbox.className = "lightbox";
        lightbox.hidden = true;
        lightbox.innerHTML =
            '<figure class="lightbox-figure"><img alt=""><figcaption></figcaption></figure>' +
            '<button type="button" class="lightbox-close" aria-label="Close preview">×</button>';
        lightbox.addEventListener("click", (e) => {
            if (!e.target.closest(".lightbox-figure img")) closeLightbox();
        });
        document.body.appendChild(lightbox);
        return lightbox;
    }

    function openLightbox(src, caption) {
        const box = getLightbox();
        box.querySelector("img").src = src;
        box.querySelector("img").alt = caption || "";
        box.querySelector("figcaption").textContent = caption || "";
        box.hidden = false;
        box.querySelector(".lightbox-close").focus();
    }

    function closeLightbox() {
        if (lightbox) lightbox.hidden = true;
    }

    document.addEventListener("click", (e) => {
        const link = e.target.closest("[data-lightbox]");
        if (!link || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey) return;
        e.preventDefault();
        openLightbox(link.getAttribute("href"), link.dataset.lightbox);
    });

    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && lightbox && !lightbox.hidden) {
            e.stopPropagation();
            closeLightbox();
        }
    });

    // ---------- Preview before upload ----------
    function formatSize(bytes) {
        return bytes < 1024 * 1024
            ? `${Math.max(1, Math.round(bytes / 1024))} KB`
            : `${(bytes / 1024 / 1024).toFixed(1)} MB`;
    }

    function setupInput(input) {
        const list = document.getElementById(input.dataset.preview);
        const errorBox = document.getElementById(input.dataset.previewError || "");
        if (!list) return;

        let files = [];
        let urls = [];

        function render() {
            urls.forEach((url) => URL.revokeObjectURL(url));
            urls = files.map((file) => URL.createObjectURL(file));
            list.replaceChildren(
                ...files.map((file, index) => {
                    const item = document.createElement("div");
                    item.className = "preview-item";

                    const link = document.createElement("a");
                    link.href = urls[index];
                    link.dataset.lightbox = file.name;
                    const img = document.createElement("img");
                    img.src = urls[index];
                    img.alt = file.name;
                    link.appendChild(img);

                    const name = document.createElement("span");
                    name.className = "preview-name";
                    name.title = file.name;
                    name.textContent = `${file.name} · ${formatSize(file.size)}`;

                    const remove = document.createElement("button");
                    remove.type = "button";
                    remove.className = "preview-remove";
                    remove.setAttribute("aria-label", `Remove ${file.name}`);
                    remove.textContent = "×";
                    remove.addEventListener("click", () => {
                        files.splice(index, 1);
                        sync();
                    });

                    item.append(link, name, remove);
                    return item;
                }),
            );
            list.hidden = files.length === 0;
        }

        // Put the kept files back into the input so the form submits them.
        function sync() {
            const transfer = new DataTransfer();
            files.forEach((file) => transfer.items.add(file));
            input.files = transfer.files;
            render();
        }

        input.addEventListener("change", () => {
            const errors = [];
            for (const file of input.files) {
                if (!ALLOWED_TYPES.includes(file.type)) {
                    errors.push(`${file.name}: only .png or .jpg images are accepted.`);
                } else if (file.size > MAX_SIZE) {
                    errors.push(`${file.name}: file size must not exceed 5MB.`);
                } else if (!files.some((f) => f.name === file.name && f.size === file.size)) {
                    files.push(file);
                }
            }
            if (!input.multiple) files = files.slice(-1);

            if (errorBox) {
                errorBox.textContent = errors.join(" ");
                errorBox.hidden = errors.length === 0;
            }
            sync();
        });

        // Reset previews when the form is cleared (e.g. after sending a comment).
        input.form?.addEventListener("reset", () => {
            files = [];
            sync();
        });
    }

    document.querySelectorAll('input[type="file"][data-preview]').forEach(setupInput);
})();

// "Export Excel" on the ticket list (IT Support / IT Manager).
(() => {
    const button = document.getElementById("export-excel");
    const statusBox = document.getElementById("export-status");
    const filtersForm = document.querySelector("form.filters");
    if (!button || !statusBox) return;

    const label = button.textContent;

    function showStatus(text, tone) {
        statusBox.textContent = text;
        statusBox.className = tone ? `message ${tone}` : "message";
        statusBox.hidden = false;
    }

    function fileNameFrom(response) {
        const header = response.headers.get("Content-Disposition") || "";
        const match = header.match(/filename="?([^"]+)"?/);
        return match ? match[1] : "tickets.xlsx";
    }

    function saveFile(blob, fileName) {
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = fileName;
        document.body.appendChild(link);
        link.click();
        link.remove();
        URL.revokeObjectURL(url);
    }

    button.addEventListener("click", async () => {
        if (button.disabled) return;

        const params = new URLSearchParams(filtersForm ? new FormData(filtersForm) : undefined);
        for (const [key, value] of [...params]) {
            if (!value) params.delete(key);
        }

        button.disabled = true;
        button.textContent = "Exporting…";
        showStatus(
            "Building the Excel file, this can take up to 30 seconds. " +
            "Please wait, the download will start by itself."
        );

        try {
            const response = await fetch(`${button.dataset.exportUrl}?${params}`, {
                credentials: "same-origin",
            });
            if (!response.ok) {
                const known = response.status === 429 || response.status === 503;
                const text = known ? await response.text() : "The export failed. Please try again.";
                showStatus(text, response.status === 429 ? "warning" : "error");
                return;
            }

            const type = response.headers.get("Content-Type") || "";
            if (!type.includes("spreadsheetml")) {
                showStatus("Your session has expired. Reload the page and log in again.", "error");
                return;
            }
            saveFile(await response.blob(), fileNameFrom(response));
            showStatus("Export finished, the file has been downloaded.", "success");
        } catch {
            showStatus("Could not reach the server. Please try again.", "error");
        } finally {
            button.disabled = false;
            button.textContent = label;
        }
    });
})();

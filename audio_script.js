// Grab DOM elements exactly matching the HTML IDs
const audioInput = document.getElementById('audioFile');
const languageSelect = document.getElementById('langSelect');
const generateBtn = document.getElementById('submitBtn');
const outputDiv = document.getElementById('output');
const resultBox = document.getElementById('resultBox');
const historyList = document.getElementById('historyList');
const refreshBtn = document.getElementById('refreshBtn');

// Our local Flask server running on port 5001
const API = 'http://127.0.0.1:5001';

// Show a message as plain text (never as HTML)
function showMessage(text, color) {
    const p = document.createElement('p');
    p.style.color = color;
    p.textContent = text;
    outputDiv.replaceChildren(p);
}

// Render the Markdown notes returned by Gemini
function renderNotes(markdown) {
    resultBox.classList.remove('hidden');
    if (typeof marked !== 'undefined') {
        outputDiv.innerHTML = marked.parse(markdown);

        // Trigger KaTeX math rendering for engineering formulas
        if (typeof renderMathInElement === 'function') {
            renderMathInElement(outputDiv, {
                delimiters: [
                    {left: '$$', right: '$$', display: true},
                    {left: '$', right: '$', display: false}
                ]
            });
        }
    } else {
        // Fallback if marked library didn't load properly
        outputDiv.textContent = markdown;
    }
}

// Load the list of saved summaries from the database
async function loadHistory() {
    try {
        const response = await fetch(`${API}/summaries`);
        const items = await response.json();
        historyList.replaceChildren();

        if (items.length === 0) {
            const li = document.createElement('li');
            li.className = 'empty';
            li.textContent = 'No saved summaries yet.';
            historyList.appendChild(li);
            return;
        }

        for (const item of items) {
            const li = document.createElement('li');
            const info = document.createElement('span');
            const date = new Date(item.created_at).toLocaleString();
            info.textContent = `${date} · ${item.language} · ${item.file_type} · ${item.file_size_kb} KB`;

            const actions = document.createElement('span');
            const viewBtn = document.createElement('button');
            viewBtn.className = 'small-btn';
            viewBtn.textContent = 'View';
            viewBtn.addEventListener('click', () => viewSummary(item.id));

            const deleteBtn = document.createElement('button');
            deleteBtn.className = 'small-btn';
            deleteBtn.textContent = 'Delete';
            deleteBtn.addEventListener('click', () => deleteSummary(item.id));

            actions.append(viewBtn, deleteBtn);
            li.append(info, actions);
            historyList.appendChild(li);
        }
    } catch (error) {
        console.error('Could not load history:', error);
    }
}

// Open one saved summary
async function viewSummary(id) {
    const response = await fetch(`${API}/summaries/${id}`);
    const data = await response.json();
    if (response.ok) {
        renderNotes(data.notes);
    } else {
        resultBox.classList.remove('hidden');
        showMessage(`Error: ${data.error}`, 'red');
    }
}

// Delete one saved summary
async function deleteSummary(id) {
    if (!confirm('Delete this summary?')) {
        return;
    }
    const response = await fetch(`${API}/summaries/${id}`, { method: 'DELETE' });
    if (response.status !== 204) {
        alert('Could not delete this summary.');
    }
    loadHistory();
}

// Listen for a direct click on the "Generate Notes" button
generateBtn.addEventListener('click', async () => {

    // Quick validation check
    if (!audioInput.files || audioInput.files.length === 0) {
        alert('Please select an audio file first!');
        return;
    }

    const file = audioInput.files[0];
    const selectedLanguage = languageSelect.value;

    // Prepare data to send to Flask backend
    const formData = new FormData();
    formData.append('audio', file);
    formData.append('language', selectedLanguage);

    // Update UI state to loading
    generateBtn.disabled = true;
    generateBtn.innerText = 'Processing Lecture...';

    // Unhide the result box and show a loading message
    resultBox.classList.remove('hidden');
    showMessage('Analyzing audio and compiling notes. Please wait...', 'gray');

    try {
        const response = await fetch(`${API}/process_audio`, {
            method: 'POST',
            body: formData
        });

        // Parse response JSON
        const data = await response.json();

        if (response.ok) {
            renderNotes(data.analysis);
            loadHistory();
        } else {
            // Show error message from backend
            showMessage(`Error: ${data.error || 'Failed to process audio'}`, 'red');
        }

    } catch (error) {
        console.error("Fetch error details:", error);
        showMessage('Error: Could not connect to the backend server. Make sure your Python Flask script is running on port 5001!', 'red');
    } finally {
        // Reset button state
        generateBtn.disabled = false;
        generateBtn.innerText = 'Generate Notes';
    }
});

refreshBtn.addEventListener('click', loadHistory);

// Show saved summaries when the page opens
loadHistory();

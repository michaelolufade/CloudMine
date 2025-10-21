const API_BASE_URL = 'http://' + "192.168.68.113" + ':5000/api';
let currentPath = '/';
let accessToken = sessionStorage.getItem('ACCESS_TOKEN') || '';
let username = sessionStorage.getItem('USER_NAME') || '';

// Initialize on load
document.addEventListener('DOMContentLoaded', () => {
    toggleLoginOut();
    if (accessToken) {
        showOnly('explorer-container');
        console.log("Current path is: " + currentPath)
        loadFiles(currentPath);
    }
});

function showOnly(visibleId) {
    const allElements = document.body.children;

    for (let el of allElements) {
        if (el.id !== visibleId && el.className !== visibleId && el.tagName !== "SCRIPT" && el.className !== "cloudmine-header") {
        el.style.display = 'none';
        } else if (el.id === visibleId || el.className === visibleId) {
        el.style.display = '';
        }
    }
    if (visibleId === "login-container") {
        const elements = document.getElementsByClassName("log-in-out-btn")

        for (let el of elements) {
            el.style.display = "none"
        }
    }

    if (visibleId === "reg-container") {
        const elements = document.getElementsByClassName("log-in-out-btn login")

        for (let el of elements) {
            el.style.display = "block"
        }
    }


}

// Utility function for better size display
function formatBytes(bytes, decimals = 2) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const dm = decimals < 0 ? 0 : decimals;
    const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(dm)) + ' ' + sizes[i];
}

function toggleLoginOut() {
    document.getElementById('reg-password').value = ""
    document.getElementById('password').value = ""
    if (accessToken) {
        document.querySelector('.login').style.display = 'none';
        document.querySelector('.logout').style.display = 'inline-block';
    } else {
        document.querySelector('.login').style.display = 'inline-block';
        document.querySelector('.logout').style.display = 'none';
    }
}


function handleSignOut() {
    accessToken = '';
    username = ''
    sessionStorage.removeItem('ACCESS_TOKEN');
    sessionStorage.removeItem('USER_NAME')
    goHome();
}

function goHome() {
    window.location.href = '/';
}

async function authenticate(event) {
    event.preventDefault();

    username = document.getElementById('username').value;
    const password = document.getElementById('password').value;
    if (!username || !password) {
        alert('Please enter both username and password.');
        return;
    }

    fetch(API_BASE_URL + '/authenticate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password })
    }).then(response => {
        return response.json();
    }).then(data => {
        if (data.token) {
            accessToken = data.token;
            sessionStorage.setItem('ACCESS_TOKEN', accessToken);
            sessionStorage.setItem('USER_NAME', username)
            alert('Login successful!');
            showOnly('explorer-container');
            loadFiles(currentPath);
        } else {
            alert('Login failed: ' + (data.error || 'Unknown error'));
        }
    }).catch(error => {
        alert('Network error. Please try again.');
        console.error('Error:', error);
    });
}

function loadFiles(path) {
    toggleLoginOut()
    const listElement = document.getElementById('file-list')
    showOnly('explorer-container');
    currentPath = path;
    document.getElementById('current-path').textContent = 'Current Path: ' + path;

    const data = apiCall(`/browse?username=${username}&path=${encodeURIComponent(path)}`)
    .then(data => {
        if (data) {
            console.log('Files in', path, data);
            listElement.innerHTML = ''; // Clear existing list

            data.forEach(item => {
                const div = document.createElement('div');
                div.className = 'file-item ' + item.type;

                let icon = "";
                if (item.type === 'folder') {
                    icon = "📁 ";
                } else {
                    icon = "📄 ";
                }

                // Display size nicely
                const size = item.type === 'file' ? ` (${formatBytes(item.size)})` : '';
                listElement.appendChild(div);

                const content = document.createElement('span');
                content.textContent = `${icon}${item.name}${size}`;
                div.appendChild(content);


                if (item.type === 'folder') {
                    div.onclick = () => {
                        const newPath = currentPath === '/' ? `/${item.name}` : `${currentPath}/${item.name}`;
                        loadFiles(newPath);
                    };
                } else {
                    let full_path = currentPath === '/' ? `/${item.name}` : `${currentPath}/${item.name}`;
                    div.onclick = () => downloadInNewTab(full_path);

                    const downloadIcon = document.createElement('span');
                    downloadIcon.textContent = ' ⬇️';
                    downloadIcon.onclick = (e) => {
                        e.stopPropagation(); // Prevent triggering the div's onclick
                        downloadInNewTab(full_path, true);
                    };
                    div.appendChild(downloadIcon);
                }
            });
        } else {
            listElement.innerHTML = 'Failed to load files.';
        }
    });
}

function createNewFolder() {
    const folderName = prompt("Enter new folder name:");
    if (!folderName) {
        alert("Folder name cannot be empty.");
        return;
    }

    apiCall('/create-folder', 'POST', { path: currentPath, folder_name: folderName })
    .then(response => {
        if (response && response.success) {
            alert(`Folder '${folderName}' created successfully.`);
            loadFiles(currentPath); // Refresh the file list
        } else {
            alert('Failed to create folder: ' + (response.error || 'Unknown error'));
        }
    });
}

function downloadInNewTab(full_path, attachment=false) {
    // Create a form
    const form = document.createElement('form');
    form.method = 'POST';
    form.action = `${API_BASE_URL}/download?username=${username}&path=${encodeURIComponent(full_path)}&attachment=${attachment}`;
    form.target = '_blank'; // Open in new tab
    form.style.display = 'none';

    // Add token as hidden input (not ideal, but more secure than query string)
    const tokenInput = document.createElement('input');
    tokenInput.type = 'hidden';
    tokenInput.name = 'Authorization-Token';
    tokenInput.value = accessToken;
    form.appendChild(tokenInput);

    // Append form to body and submit
    document.body.appendChild(form);
    form.submit();
    document.body.removeChild(form);
    }


function navigateUp() {
    if (currentPath === '/' || currentPath === '') return; // Already at root

    const pathParts = currentPath.split('/').filter(part => part);
    pathParts.pop(); // Remove last part
    const newPath = '/' + pathParts.join('/');
    loadFiles(newPath || '/');
}

async function handleUpload() {
    const fileInput = document.getElementById('file-input');
    const progressContainer = document.getElementById('progress-container')
    const progressBar = document.getElementById('uploadProgress');
    const files = fileInput.files;
    for (const file of files) {
        progressContainer.style.display = 'block';
        progressBar.value = 0;
        console.log('Uploading file:', file.name, 'to path:', currentPath);
        let path = currentPath

        const formData = new FormData();
        formData.append('file', file);
        formData.append('path', path);
        formData.append('username', username);

        const xhr = new XMLHttpRequest();
        xhr.open('POST', API_BASE_URL + '/upload');
        xhr.setRequestHeader('Authorization-Token', accessToken);

        // Update progress bar
        xhr.upload.addEventListener('progress', (event) => {
            if (event.lengthComputable) {
            const percent = (event.loaded / event.total) * 100;
            console.log(`Upload progress: ${percent.toFixed(2)}%`);
            document.getElementById('uploadProgress').value = percent;
            }
        });

        xhr.onload = () => {
            if (xhr.status === 201) {
            new Notification('Upload complete', {
                body: `File '${file.name}' uploaded successfully.`,
            });
            document.getElementById('uploadProgress').value = 0;
            } else {
            alert('Upload failed: ' + xhr.statusText);
            }
            progressContainer.style.display = 'none';
            loadFiles(currentPath); // Refresh file list
            fileInput.value = ''; // Clear the input
        };

        xhr.onerror = () => {
            alert('Upload error occurred.');
            progressContainer.style.display = 'none';
        };

        xhr.send(formData);
    }
}

function isValidPassword(password) {
    const re = /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^A-Za-z\d\s]).{8,}$/;
    return re.test(password);
}

function isValidEmail(email) {
    const re = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return re.test(String(email).toLowerCase());
}

async function registerUser(event) {
    event.preventDefault();
    const inviteCode = document.getElementById('code').value
    const username = document.getElementById('reg-username').value;
    const password = document.getElementById('reg-password').value;
    const email = document.getElementById('email').value;

    if (!username || !password || !email) {
        alert('Please fill in all fields.');
        return;
    }

    if (!isValidPassword(password)) {
        alert("Password must be at least 8 characters long and include at least one uppercase letter, one lowercase letter, one number, and one special character.");
        return;
    }

    if (!isValidEmail(email)) {
        alert("Please enter a valid email address.");
        return;
    }

    try {
        const response = await apiCall('/register', 'POST', { username, password, email, inviteCode });
        console.log("registration attempt done")
        if (response === null) {
            return
        }

        alert('Registration successful! You can now log in.');
        showOnly('login-container');
    }
    catch (error) {
        console.error('Error:', error);
    }
}

async function apiCall(endpoint, method = 'GET', body = null, contentType = 'application/json') {
    const headers = {
        'Authorization-Token': accessToken,
        'Content-Type': 'application/json'
    };

    const config = {
        method: method,
        headers: headers
    };

    if (method !== 'GET' && body) {
        config.body = JSON.stringify({ ...body, username });
    }

    try {
        console.log('Making API call to:', API_BASE_URL + endpoint, config);
        const response = await fetch(API_BASE_URL + endpoint, config);

        if (response.status === 401) {
            console.log('Unauthorized response:', response);
            alert("Session expired, please log in again.");
            accessToken = '';
            sessionStorage.removeItem('ACCESS_TOKEN');
            sessionStorage.removeItem('USER_NAME')
            showOnly('login-container');
            return null;
        }

        console.log("immediately after")
        console.log(response)

        if (!response.ok) {
            const errorData = await response.json();
            console.log("error")
            console.log(errorData)
            alert(`API Error: ${errorData.error}`);
            if (response.status === 419) {
                handleSignOut()
            }
        }

        return response.json();

    } catch (error) {
        alert('Network Error: Could not connect to the server.');
        console.error('Fetch error:', error);
        return null;
    }
}


const passwordInput = document.getElementById('reg-password');
const lengthRule = document.getElementById('length');
const uppercaseRule = document.getElementById('uppercase');
const lowercaseRule = document.getElementById('lowercase');
const numberRule = document.getElementById('number');
const specialRule = document.getElementById('special');


function validatePasswordCriteria(value) {
    // Rule 1: Length
    toggleRule(lengthRule, value.length >= 8);

    // Rule 2: Uppercase
    toggleRule(uppercaseRule, /[A-Z]/.test(value));

    // Rule 3: Lowercase
    toggleRule(lowercaseRule, /[a-z]/.test(value))

    // Rule 3: Number
    toggleRule(numberRule, /\d/.test(value));

    // Rule 4: Special character
    toggleRule(specialRule, /[!@#$%^&*(),.?":{}|<>]/.test(value));
}

function toggleRule(element, isValid) {
    element.classList.toggle('valid', isValid);
    element.classList.toggle('invalid', !isValid);
}

passwordInput.addEventListener('input', () => {
    validatePasswordCriteria(passwordInput.value);
});
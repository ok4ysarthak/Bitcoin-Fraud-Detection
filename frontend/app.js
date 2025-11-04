document.addEventListener("DOMContentLoaded", () => {
    
    const API_URL = "http://127.0.0.1:5000"; // Our Flask API
    
    // Global state for pagination
    let currentWalletPage = 1;
    let currentTxPage = 1;
    let totalWalletPages = 1;
    let totalTxPages = 1;

    // --- Element Selectors ---
    const loadingDiv = document.getElementById("loading");
    
    // Live Feed
    const liveFeedBody = document.getElementById("liveFeedBody");
    
    // Wallet Section
    const walletSearchInput = document.getElementById("walletSearchInput");
    const walletSearchButton = document.getElementById("walletSearchButton");
    const walletTableBody = document.getElementById("walletTableBody");
    const walletPaginationDiv = document.getElementById("walletPagination");
    
    // Transaction Section
    const txSearchInput = document.getElementById("txSearchInput");
    const txSearchButton = document.getElementById("txSearchButton");
    const txTableBody = document.getElementById("txTableBody");
    const txPaginationDiv = document.getElementById("txPagination");

    // --- Helper Functions ---
    function getRiskClassText(riskClass) {
        // You MUST update this to match your dataset's classes
        switch (riskClass) {
            case 0: return "Licit (Safe)";
            case 1: return "Illicit (Scam)";
            case 2: return "Illicit (Phishing)";
            case 3: return "Illicit (Mining Pool)";
            default: return `Illicit Class (${riskClass})`;
        }
    }
    
    function showError(element, message) {
        element.innerHTML = `<tr><td colspan="100%" class="error-message">${message}</td></tr>`;
    }

    // --- Live Feed Logic ---
    async function fetchLatestTransactions() {
        try {
            const response = await fetch(`${API_URL}/get_latest_transactions?limit=10`);
            const transactions = await response.json();
            
            if (response.ok && transactions.length > 0) {
                liveFeedBody.innerHTML = ""; // Clear old feed
                transactions.forEach(tx => {
                    const item = document.createElement("div");
                    item.className = "live-tx-item";
                    item.innerHTML = `
                        <div class="live-tx-id"><strong>TX:</strong> ${tx.tx_id.substring(0, 15)}...${tx.tx_id.substring(tx.tx_id.length - 15)}</div>
                        <div class="live-tx-meta">
                            <span class="risk class-${tx.risk_class}">Risk: ${(tx.risk_probability * 100).toFixed(1)}% (${getRiskClassText(tx.risk_class)})</span>
                            <span>Wallet: ${tx.wallet_id.substring(0, 15)}...</span>
                            <span>Wallet Score: ${tx.wallet_score}/10</span>
                        </div>
                    `;
                    liveFeedBody.appendChild(item);
                });
            }
        } catch (error) { console.error("Live feed error:", error); }
    }

    // --- Wallet Database Logic ---
    async function fetchWallets(page = 1) {
        currentWalletPage = page;
        walletTableBody.innerHTML = `<tr><td colspan="5">Loading...</td></tr>`;
        try {
            const response = await fetch(`${API_URL}/get_all_wallets?page=${page}`);
            const data = await response.json();
            
            if (response.ok) {
                totalWalletPages = data.total_pages;
                renderWalletTable(data.wallets);
                renderPagination(walletPaginationDiv, currentWalletPage, totalWalletPages, fetchWallets, data.total_wallets);
            } else {
                showError(walletTableBody, data.message || "Error fetching wallets.");
            }
        } catch (error) {
            showError(walletTableBody, "Could not connect to API server.");
        }
    }

    function renderWalletTable(wallets) {
        walletTableBody.innerHTML = "";
        if (wallets.length === 0) {
            walletTableBody.innerHTML = `<tr><td colspan="5">No wallets found.</td></tr>`;
            return;
        }
        
        wallets.forEach(wallet => {
            const score = wallet.wallet_score / 10.0;
            let scoreClass = "score";
            if (score < 4.0) scoreClass += " low";
            else if (score < 7.0) scoreClass += " medium";
            else scoreClass += " high";

            const row = document.createElement('tr');
            row.innerHTML = `
                <td>${wallet.wallet_id}</td>
                <td class="${scoreClass}">${score.toFixed(1)} / 10</td>
                <td>${wallet.total_txns}</td>
                <td>${wallet.total_illicit}</td>
                <td>${(wallet.illicit_rate * 100).toFixed(2)}%</td>
            `;
            walletTableBody.appendChild(row);
        });
    }

    walletSearchButton.addEventListener('click', async () => {
        const walletId = walletSearchInput.value.trim();
        if (!walletId) {
            fetchWallets(1); // Reset to full list if search is empty
            return;
        }
        walletTableBody.innerHTML = `<tr><td colspan="5">Searching...</td></tr>`;
        try {
            const response = await fetch(`${API_URL}/get_score/${walletId}`);
            const data = await response.json();
            if (response.ok) {
                renderWalletTable([data]); // Render a table with just one item
                walletPaginationDiv.innerHTML = `<p>Showing search result for ${walletId}. <a href="#" id="clearWalletSearch">Clear</a></p>`;
                document.getElementById('clearWalletSearch').onclick = (e) => {
                    e.preventDefault();
                    walletSearchInput.value = "";
                    fetchWallets(1);
                }
            } else {
                showError(walletTableBody, data.message || "Wallet not found.");
            }
        } catch (error) {
            showError(walletTableBody, "Could not connect to API server.");
        }
    });

    // --- Transaction Database Logic ---
    async function fetchTransactions(page = 1) {
        currentTxPage = page;
        txTableBody.innerHTML = `<tr><td colspan="4">Loading...</td></tr>`;
        try {
            const response = await fetch(`${API_URL}/get_all_transactions?page=${page}`);
            const data = await response.json();
            
            if (response.ok) {
                totalTxPages = data.total_pages;
                renderTransactionTable(data.transactions);
                renderPagination(txPaginationDiv, currentTxPage, totalTxPages, fetchTransactions, data.total_transactions);
            } else {
                showError(txTableBody, data.message || "Error fetching transactions.");
            }
        } catch (error) {
            showError(txTableBody, "Could not connect to API server.");
        }
    }

    function renderTransactionTable(transactions) {
        txTableBody.innerHTML = "";
        if (transactions.length === 0) {
            txTableBody.innerHTML = `<tr><td colspan="4">No transactions found.</td></tr>`;
            return;
        }
        
        transactions.forEach(tx => {
            const riskClassText = getRiskClassText(tx.risk_class);
            const riskClassColor = `risk class-${tx.risk_class}`;

            const row = document.createElement('tr');
            row.innerHTML = `
                <td>${tx.tx_id}</td>
                <td>${tx.wallet_id}</td>
                <td class="${riskClassColor}">${riskClassText}</td>
                <td class="risk class-${tx.risk_class}">${(tx.risk_probability * 100).toFixed(2)}%</td>
            `;
            txTableBody.appendChild(row);
        });
    }

    txSearchButton.addEventListener('click', async () => {
        const txId = txSearchInput.value.trim();
        if (!txId) {
            fetchTransactions(1); // Reset to full list if search is empty
            return;
        }
        txTableBody.innerHTML = `<tr><td colspan="4">Searching...</td></tr>`;
        try {
            const response = await fetch(`${API_URL}/get_tx_risk/${txId}`);
            const data = await response.json();
            if (response.ok) {
                renderTransactionTable([data]); // Render a table with just one item
                txPaginationDiv.innerHTML = `<p>Showing search result for ${txId}. <a href="#" id="clearTxSearch">Clear</a></p>`;
                document.getElementById('clearTxSearch').onclick = (e) => {
                    e.preventDefault();
                    txSearchInput.value = "";
                    fetchTransactions(1);
                }
            } else {
                showError(txTableBody, data.message || "Transaction not found.");
            }
        } catch (error) {
            showError(txTableBody, "Could not connect to API server.");
        }
    });

    // --- Universal Pagination Renderer ---
    function renderPagination(element, currentPage, totalPages, fetchFunction, totalCount) {
        element.innerHTML = "";
        if (totalPages <= 1) return;

        let prevDisabled = currentPage === 1 ? "disabled" : "";
        let nextDisabled = currentPage === totalPages ? "disabled" : "";

        const prevButton = document.createElement('button');
        prevButton.innerText = "« Previous";
        prevButton.disabled = prevDisabled;
        prevButton.addEventListener('click', () => fetchFunction(currentPage - 1));

        const pageInfo = document.createElement('span');
        pageInfo.innerText = `Page ${currentPage} of ${totalPages} (Total: ${totalCount})`;

        const nextButton = document.createElement('button');
        nextButton.innerText = "Next »";
        nextButton.disabled = nextDisabled;
        nextButton.addEventListener('click', () => fetchFunction(currentPage + 1));
        
        element.appendChild(prevButton);
        element.appendChild(pageInfo);
        element.appendChild(nextButton);
    }

    // --- Initial Page Load ---
    fetchLatestTransactions(); // Start live feed
    setInterval(fetchLatestTransactions, 10000); // Refresh live feed every 10s
    
    fetchWallets(1); // Load first page of wallets
    fetchTransactions(1); // Load first page of transactions
});
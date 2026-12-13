
const calculateButton = document.getElementById("calculateButton");
const results = document.getElementById("financialResults");
const aiInsightsBox = document.getElementById("aiExpenseInsights");

let financeChart = null;

function readNonNegativeField(id) {
    const el = document.getElementById(id);
    if (!el || el.value === "") {
        return 0;
    }
    return Number(el.value);
}

if (calculateButton && results) {
    calculateButton.addEventListener("click", async function () {
        const revenue = Number(document.getElementById("revenue").value || 0);
        let expenses = Number(document.getElementById("expenses").value || 0);

        const breakdown = {
            salaries: readNonNegativeField("catSalaries"),
            infrastructure: readNonNegativeField("catInfrastructure"),
            marketing: readNonNegativeField("catMarketing"),
            operations: readNonNegativeField("catOperations"),
            other: readNonNegativeField("catOther")
        };

        const breakdownTotal = Object.values(breakdown).reduce((a, b) => a + b, 0);
        if (expenses === 0 && breakdownTotal > 0) {
            expenses = breakdownTotal;
            document.getElementById("expenses").value = breakdownTotal.toFixed(2);
        }

        const allValues = [revenue, expenses, ...Object.values(breakdown)];
        if (allValues.some(v => !Number.isFinite(v) || v < 0)) {
            results.textContent = "Please enter valid non-negative values.";
            return;
        }

        const providerEl = document.getElementById("expenseProvider");
        const providerChoice = providerEl ? providerEl.value : "auto";
        const includeAi = providerChoice !== "none";
        const notesEl = document.getElementById("expenseNotes");
        const notes = notesEl ? notesEl.value.trim() : "";

        calculateButton.disabled = true;
        calculateButton.textContent = includeAi ? "Calculating & Analyzing..." : "Calculating...";

        if (aiInsightsBox) {
            aiInsightsBox.hidden = true;
            aiInsightsBox.replaceChildren();
        }

        try {
            const csrfToken = document.querySelector(
                'meta[name="csrf-token"]'
            )?.content;

            const headers = {
                "Content-Type": "application/json"
            };

            if (csrfToken) {
                headers["X-CSRFToken"] = csrfToken;
            }

            const response = await fetch("/api/calculate-expenses", {
                method: "POST",
                headers,
                body: JSON.stringify({
                    revenue,
                    expenses,
                    breakdown,
                    notes,
                    provider: providerChoice === "none" ? "auto" : providerChoice,
                    include_ai: includeAi
                })
            });

            const data = await response.json();

            if (!response.ok || !data.success) {
                throw new Error(
                    data.error || data.message || "Calculation failed."
                );
            }

            const result = data.result;

            results.replaceChildren();

            const values = [
                `Revenue: ₹${result.revenue.toLocaleString("en-IN")}`,
                `Expenses: ₹${result.expenses.toLocaleString("en-IN")}`,
                `${result.status}: ₹${Math.abs(result.profit_or_loss).toLocaleString("en-IN")}`,
                `Profit margin: ${result.profit_margin}%`,
                `Expense ratio: ${result.expense_ratio}%`
            ];

            values.forEach(value => {
                const paragraph = document.createElement("p");
                paragraph.textContent = value;
                results.appendChild(paragraph);
            });

            if (aiInsightsBox && data.ai_analysis) {
                aiInsightsBox.hidden = false;
                const title = document.createElement("h3");
                if (data.ai_analysis.available && data.ai_analysis.insights) {
                    title.textContent = `AI Financial Insights (${data.ai_analysis.provider})`;
                    const content = document.createElement("div");
                    content.className = "ai-insights-text";
                    content.textContent = data.ai_analysis.insights;
                    aiInsightsBox.appendChild(title);
                    aiInsightsBox.appendChild(content);
                } else {
                    title.textContent = "AI Financial Insights";
                    const note = document.createElement("p");
                    note.textContent = data.ai_analysis.message || "AI analysis unavailable.";
                    aiInsightsBox.appendChild(title);
                    aiInsightsBox.appendChild(note);
                }
            }

            const canvas = document.getElementById("financeChart");

            if (canvas && typeof Chart !== "undefined") {
                if (financeChart) {
                    financeChart.destroy();
                }

                const hasBreakdown = result.breakdown && Object.keys(result.breakdown).length > 0;
                const chartLabels = hasBreakdown
                    ? ["Revenue", ...Object.keys(result.breakdown).map(k => k.charAt(0).toUpperCase() + k.slice(1))]
                    : ["Revenue", "Expenses"];
                const chartData = hasBreakdown
                    ? [result.revenue, ...Object.values(result.breakdown)]
                    : [result.revenue, result.expenses];

                financeChart = new Chart(canvas, {
                    type: "doughnut",
                    data: {
                        labels: chartLabels,
                        datasets: [{
                            data: chartData
                        }]
                    },
                    options: {
                        responsive: true,
                        plugins: {
                            legend: {
                                position: "bottom"
                            }
                        }
                    }
                });
            }

        } catch (error) {
            results.textContent = error.message;
        } finally {
            calculateButton.disabled = false;
            calculateButton.textContent = "Calculate & Analyze";
        }
    });
}

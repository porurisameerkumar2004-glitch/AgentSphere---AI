
document.addEventListener("DOMContentLoaded", function () {

    // Mobile sidebar
    const menuToggle = document.getElementById("menuToggle");
    const sidebar = document.getElementById("sidebar");

    if (menuToggle && sidebar) {
        menuToggle.addEventListener("click", function (event) {
            event.stopPropagation();
            sidebar.classList.toggle("open");
        });
    }

    // Close sidebar after clicking outside it
    document.addEventListener("click", function (event) {

        if (!sidebar || !menuToggle) return;

        const clickedOutside =
            !sidebar.contains(event.target) &&
            !menuToggle.contains(event.target);

        if (clickedOutside) {
            sidebar.classList.remove("open");
        }
    });

});

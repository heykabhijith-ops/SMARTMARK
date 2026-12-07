/**
 * SmartMark Core UI Logic
 * Handles: Sidebar, Notifications, Scroll Reveals, Counters, and Role Selection
 */
document.addEventListener("DOMContentLoaded", () => {
    const body = document.body;
    const menuToggle = document.getElementById("menu-toggle");
    const sidebar = document.getElementById("app-sidebar");
    const revealNodes = document.querySelectorAll("[data-reveal]");
    const counters = document.querySelectorAll("[data-count]");
    const roleSelect = document.getElementById("id_role");
    const roleFields = document.querySelectorAll("[data-role-field]");
    const roleNameWrapper = document.querySelector("[data-role-name] label");

    // Initialize Toast Container
    const toastStack = document.createElement("div");
    toastStack.className = "toast-stack";
    document.body.appendChild(toastStack);

    /**
     * Notification Engine
     */
    const notify = (message, tone = "info", duration = 3500) => {
        const toast = document.createElement("div");
        toast.className = `smartmark-toast smartmark-toast-${tone}`;
        
        // Structure for better styling (adds a small indicator dot)
        toast.innerHTML = `
            <div class="flex items-center gap-3">
                <div class="h-2 w-2 rounded-full bg-current animate-pulse"></div>
                <span>${message}</span>
            </div>
        `;
        
        toastStack.appendChild(toast);
        
        // Manual Dismissal
        toast.addEventListener("click", () => {
            toast.classList.remove("is-visible");
            setTimeout(() => toast.remove(), 300);
        });
        
        // Entrance Animation
        requestAnimationFrame(() => toast.classList.add("is-visible"));
        
        // Auto-Dismissal
        if (duration > 0) {
            window.setTimeout(() => {
                if (toast.parentElement) {
                    toast.classList.remove("is-visible");
                    window.setTimeout(() => toast.remove(), 300);
                }
            }, duration);
        }
    };

    window.smartMarkNotify = notify;

    /**
     * Django Backend Message Integration
     */
    const djangoMessages = document.getElementById("django-messages");
    if (djangoMessages) {
        const messageDivs = djangoMessages.querySelectorAll(".message");
        messageDivs.forEach((div, index) => {
            const messageText = div.textContent.trim();
            const messageTags = div.dataset.tags || "";
            
            let tone = "info";
            if (messageTags.includes("success")) tone = "success";
            else if (messageTags.includes("error")) tone = "error";
            else if (messageTags.includes("warning")) tone = "warning";
            
            setTimeout(() => notify(messageText, tone), 400 + (index * 250));
        });
    }

    /**
     * Mobile Navigation
     */
    if (menuToggle) {
        menuToggle.addEventListener("click", () => {
            body.classList.toggle("sidebar-open");
            sidebar?.classList.toggle("-translate-x-full");
        });
    }

    /**
     * Intersection Observer (Scroll Reveals)
     */
    if (revealNodes.length) {
        const observer = new IntersectionObserver((entries) => {
            entries.forEach((entry) => {
                if (entry.isIntersecting) {
                    entry.target.classList.add("is-visible");
                    observer.unobserve(entry.target);
                }
            });
        }, { threshold: 0.14 });

        revealNodes.forEach((node, index) => {
            // Staggered delay for elements in view at the same time
            node.style.transitionDelay = `${Math.min(index * 80, 400)}ms`;
            observer.observe(node);
        });
    }

    /**
     * Dashboard Counter Animation (Cubic Easing)
     */
    counters.forEach((counter) => {
        const target = Number(counter.dataset.count || "0");
        if (!Number.isFinite(target)) return;

        const suffix = counter.dataset.suffix || "";
        const duration = 1200; // Increased duration for smoother feel
        const start = performance.now();

        const update = (now) => {
            const progress = Math.min((now - start) / duration, 1);
            // Cubic out easing: 1 - (1 - x)^3
            const eased = 1 - Math.pow(1 - progress, 3);
            
            const value = target % 1 === 0
                ? Math.round(target * eased)
                : (target * eased).toFixed(1);
            
            counter.textContent = `${value}${suffix}`;
            
            if (progress < 1) {
                requestAnimationFrame(update);
            } else {
                counter.textContent = `${target}${suffix}`;
            }
        };

        requestAnimationFrame(update);
    });

    /**
     * Dynamic Signup Role Fields
     */
    if (roleSelect && roleFields.length) {
        const syncRoleFields = () => {
            const selectedRole = roleSelect.value;
            roleFields.forEach((field) => {
                field.classList.toggle("hidden", field.dataset.roleField !== selectedRole);
            });
            
            if (roleNameWrapper) {
                roleNameWrapper.textContent = selectedRole === "teacher" ? "Full Faculty Name" : "Student Full Name";
            }
        };

        roleSelect.addEventListener("change", syncRoleFields);
        syncRoleFields();
    }

    /**
     * Declarative Notifications (via data-notify attribute)
     */
    document.querySelectorAll("[data-notify]").forEach((element) => {
        element.addEventListener("click", () => {
            notify(element.dataset.notify, element.dataset.notifyTone || "info");
        });
    });
});
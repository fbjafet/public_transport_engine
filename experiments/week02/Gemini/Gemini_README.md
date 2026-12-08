# Contact Form Application (`/contact`)

A responsive, single-page web application simulating an interactive `/contact` route. Built with clean HTML5, Tailwind CSS, and vanilla JavaScript, this project demonstrates client-to-server form handling, regex-based email validation, inline error states, and a dynamic confirmation screen.

## ✨ Features

* **Simulated `/contact` Route Environment:** Features a realistic browser URL bar and active route status indicator.
* **Mandatory Field Enforcement:** Prevents submission if the **Full Name**, **Email Address**, or **Message** fields are left empty or contain only whitespace.
* **Simulated Server-Side Validation:** Mimics asynchronous network latency (`600ms`) and validates email formatting against standard regex patterns (`RFC 5322`).
* **Accessible Error Handling:** Displays both a global error banner and field-specific inline error messages that clear automatically as the user types.
* **Confirmation View:** Smoothly transitions to a *"Thanks for your message!"* screen displaying a summary of the submitted data, with an option to reset and send another message.

## 🛠️ Tech Stack

* **HTML5:** Semantic structure and accessible form labels.
* **Tailwind CSS (via CDN):** Utility-first styling, responsive layout, and smooth UI transitions.
* **Lucide Icons:** Crisp, lightweight vector icons.
* **Vanilla JavaScript:** State management, simulated server-side validation, and DOM manipulation.

## 🚀 Getting Started

Because this application is self-contained in a single HTML file with CDN dependencies, no build tools or package installations are required.

### Running Locally
1. Clone this repository to your local machine:
   ```bash
   git clone https://github.com/your-username/contact-form-app.git
   ```
2. Navigate into the project directory:
   ```bash
   cd contact-form-app
   ```
3. Open `index.html` directly in any modern web browser, or serve it using a local development server (e.g., VS Code Live Server or `npx serve`).

## 🧠 How It Works

1. **Form Interception:** The `handleFormSubmit(event)` function intercepts the default form submission (`event.preventDefault()`) and clears any existing error states.
2. **Loading State:** `setLoadingState(true)` disables the submit button and displays a loading spinner to simulate an API request.
3. **Validation Engine:** `simulatedServerValidation(data)` inspects the payload:
   * Trims whitespace from `fullName` and `message` to ensure actual content exists.
   * Tests `email` against `/^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/`.
4. **Conditional Rendering:** 
   * **On Failure:** `renderErrors(errors)` highlights invalid inputs in red and reveals descriptive error messages.
   * **On Success:** `showSuccessConfirmation(data)` hides the form container and renders the confirmation view populated with the user's submitted details.

## 📄 Project Source Code (`index.html`)

Below is the complete source code included in `index.html`:

```html
<!DOCTYPE html>
<html lang="en" class="h-full bg-slate-50">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Contact Us - Interactive Form</title>
  <!-- Tailwind CSS CDN -->
  <script src="https://cdn.tailwindcss.com"></script>
  <!-- Inter Font -->
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
  <!-- Lucide Icons -->
  <script src="https://unpkg.com/lucide@latest"></script>
  <script>
    tailwind.config = {
      theme: {
        extend: {
          fontFamily: {
            sans: ['Inter', 'sans-serif'],
          },
        }
      }
    }
  </script>
</head>
<body class="h-full font-sans antialiased text-slate-800 flex flex-col justify-between">

  <!-- Header / Navigation Bar Simulation -->
  <header class="bg-white border-b border-slate-200 sticky top-0 z-50">
    <div class="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
      <div class="flex justify-between items-center h-16">
        <!-- Logo / Brand -->
        <div class="flex items-center space-x-3">
          <div class="w-9 h-9 bg-indigo-600 rounded-xl flex items-center justify-center text-white font-bold shadow-md shadow-indigo-200">
            <i data-lucide="send" class="w-5 h-5"></i>
          </div>
          <span class="font-bold text-xl text-slate-900 tracking-tight">ApexLabs</span>
        </div>

        <!-- Simulated Browser URL Bar Context -->
        <div class="hidden sm:flex items-center bg-slate-100 hover:bg-slate-200/70 transition-colors border border-slate-300/70 rounded-full px-4 py-1.5 text-xs text-slate-600 w-72 md:w-96 shadow-inner">
          <i data-lucide="lock" class="w-3.5 h-3.5 text-emerald-600 mr-2 flex-shrink-0"></i>
          <span class="text-slate-400 select-none">https://example.com</span>
          <span class="font-semibold text-indigo-600">/contact</span>
        </div>

        <!-- Navigation Links -->
        <nav class="flex items-center space-x-1 sm:space-x-4 text-sm font-medium">
          <button onclick="navigateTo('/')" id="nav-home" class="px-3 py-2 rounded-lg text-slate-600 hover:text-slate-900 hover:bg-slate-100 transition-colors">Home</button>
          <button onclick="navigateTo('/contact')" id="nav-contact" class="px-3 py-2 rounded-lg text-indigo-600 bg-indigo-50 font-semibold transition-colors">Contact</button>
        </nav>
      </div>
    </div>
  </header>

  <!-- Main Content Area -->
  <main class="flex-grow flex items-center justify-center py-12 px-4 sm:px-6 lg:px-8">
    <div class="w-full max-w-xl">
      
      <!-- Simulated Route Banner -->
      <div class="mb-6 flex items-center justify-between text-xs text-slate-500 bg-white px-4 py-2.5 rounded-lg border border-slate-200 shadow-sm">
        <div class="flex items-center space-x-2">
          <span class="inline-block w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse"></span>
          <span>Active Route: <code class="bg-slate-100 text-indigo-700 px-1.5 py-0.5 rounded font-mono text-xs">/contact</code></span>
        </div>
        <span class="text-slate-400">Server Status: <span class="text-emerald-600 font-medium">Online</span></span>
      </div>

      <!-- Main Card Container -->
      <div class="bg-white rounded-2xl shadow-xl shadow-slate-200/50 border border-slate-200/80 overflow-hidden transition-all duration-300">
        
        <!-- View 1: Contact Form -->
        <div id="contact-form-view" class="p-6 sm:p-10">
          <div class="text-center sm:text-left mb-8">
            <h1 class="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">Get in touch</h1>
            <p class="text-slate-500 mt-2 text-sm sm:text-base">Have a question or feedback? We'd love to hear from you. Fill out the form below.</p>
          </div>

          <!-- Server Response Global Banner -->
          <div id="global-error" class="hidden mb-6 p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm flex items-start space-x-3 animate-fade-in">
            <i data-lucide="alert-circle" class="w-5 h-5 text-red-500 flex-shrink-0 mt-0.5"></i>
            <div id="global-error-message">Please fix the highlighted errors before submitting.</div>
          </div>

          <form id="contact-form" onsubmit="handleFormSubmit(event)" novalidate class="space-y-6">
            
            <!-- Full Name Input -->
            <div>
              <label for="fullName" class="block text-sm font-semibold text-slate-700 mb-2">
                Full Name <span class="text-red-500">*</span>
              </label>
              <div class="relative rounded-lg shadow-sm">
                <div class="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-slate-400">
                  <i data-lucide="user" class="w-4 h-4"></i>
                </div>
                <input 
                  type="text" 
                  id="fullName" 
                  name="fullName"
                  placeholder="John Doe"
                  oninput="clearFieldError('fullName')"
                  class="block w-full pl-10 pr-3.5 py-3 border border-slate-300 rounded-xl text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm transition-all"
                >
              </div>
              <!-- Error Text -->
              <p id="fullName-error" class="hidden mt-2 text-xs font-medium text-red-600 flex items-center space-x-1">
                <i data-lucide="x-circle" class="w-3.5 h-3.5"></i>
                <span id="fullName-error-text">Name is required.</span>
              </p>
            </div>

            <!-- Email Address Input -->
            <div>
              <label for="email" class="block text-sm font-semibold text-slate-700 mb-2">
                Email Address <span class="text-red-500">*</span>
              </label>
              <div class="relative rounded-lg shadow-sm">
                <div class="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-slate-400">
                  <i data-lucide="mail" class="w-4 h-4"></i>
                </div>
                <input 
                  type="email" 
                  id="email" 
                  name="email"
                  placeholder="user@example.com"
                  oninput="clearFieldError('email')"
                  class="block w-full pl-10 pr-3.5 py-3 border border-slate-300 rounded-xl text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm transition-all"
                >
              </div>
              <!-- Error Text -->
              <p id="email-error" class="hidden mt-2 text-xs font-medium text-red-600 flex items-center space-x-1">
                <i data-lucide="x-circle" class="w-3.5 h-3.5"></i>
                <span id="email-error-text">Please enter a valid email address.</span>
              </p>
            </div>

            <!-- Message Textarea -->
            <div>
              <label for="message" class="block text-sm font-semibold text-slate-700 mb-2">
                Message <span class="text-red-500">*</span>
              </label>
              <div class="relative rounded-lg shadow-sm">
                <textarea 
                  id="message" 
                  name="message" 
                  rows="4"
                  placeholder="Write your message here..."
                  oninput="clearFieldError('message')"
                  class="block w-full p-3.5 border border-slate-300 rounded-xl text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm transition-all resize-y"
                ></textarea>
              </div>
              <!-- Error Text -->
              <p id="message-error" class="hidden mt-2 text-xs font-medium text-red-600 flex items-center space-x-1">
                <i data-lucide="x-circle" class="w-3.5 h-3.5"></i>
                <span id="message-error-text">Message field cannot be empty.</span>
              </p>
            </div>

            <!-- Submit Button -->
            <button 
              type="submit" 
              id="submit-btn"
              class="w-full flex justify-center items-center py-3.5 px-4 border border-transparent rounded-xl shadow-md text-sm font-semibold text-white bg-indigo-600 hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 transition-all duration-200"
            >
              <span id="btn-text" class="flex items-center">
                Send Message
                <i data-lucide="send" class="w-4 h-4 ml-2"></i>
              </span>
              <!-- Spinner (Hidden by default) -->
              <span id="btn-spinner" class="hidden flex items-center">
                <svg class="animate-spin -ml-1 mr-3 h-5 w-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                  <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                  <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                </svg>
                Processing validation...
              </span>
            </button>
          </form>
        </div>

        <!-- View 2: Success Confirmation Page (Hidden by default) -->
        <div id="success-view" class="hidden p-8 sm:p-12 text-center">
          <div class="mx-auto w-16 h-16 bg-emerald-100 rounded-full flex items-center justify-center text-emerald-600 mb-6 shadow-md shadow-emerald-50">
            <i data-lucide="check-circle-2" class="w-10 h-10"></i>
          </div>

          <h2 class="text-3xl font-extrabold text-slate-900 tracking-tight mb-2">Thanks for your message!</h2>
          <p class="text-slate-600 text-sm sm:text-base max-w-md mx-auto mb-8">
            We have received your communication and our support team will get back to you shortly.
          </p>

          <!-- Submitted Data Summary Card -->
          <div class="bg-slate-50 border border-slate-200 rounded-xl p-4 mb-8 text-left space-y-2 text-xs sm:text-sm">
            <div class="flex justify-between border-b border-slate-200/60 pb-2">
              <span class="text-slate-500 font-medium">From:</span>
              <span id="summary-name" class="font-semibold text-slate-800"></span>
            </div>
            <div class="flex justify-between border-b border-slate-200/60 pb-2">
              <span class="text-slate-500 font-medium">Email:</span>
              <span id="summary-email" class="font-semibold text-slate-800"></span>
            </div>
            <div class="pt-1">
              <span class="text-slate-500 font-medium block mb-1">Message Preview:</span>
              <span id="summary-message" class="text-slate-700 italic block bg-white p-2.5 rounded border border-slate-200 text-xs overflow-hidden text-ellipsis"></span>
            </div>
          </div>

          <button 
            onclick="resetFormView()"
            class="inline-flex items-center justify-center px-6 py-3 border border-slate-300 shadow-sm text-sm font-semibold rounded-xl text-slate-700 bg-white hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 transition-all"
          >
            <i data-lucide="arrow-left" class="w-4 h-4 mr-2"></i>
            Send Another Message
          </button>
        </div>

      </div>

      <!-- Info Footer -->
      <p class="text-center text-xs text-slate-400 mt-6">
        Protected with simulated server-side regex validation &bull; ApexLabs &copy; 2026
      </p>

    </div>
  </main>

  <footer class="bg-white border-t border-slate-200 py-4 text-center text-xs text-slate-500">
    ApexLabs Interactive Route Simulation (/contact)
  </footer>

  <!-- Application Logic Script -->
  <script>
    // Initialize icons
    lucide.createIcons();

    /**
     * Navigation helper
     */
    function navigateTo(route) {
      if (route === '/') {
        alert("Navigating to Home. Click 'Contact' to return to /contact.");
      }
    }

    /**
     * Simulated Server-Side Validation Logic
     * Ensures mandatory fields are present and email is well-formed.
     */
    function simulatedServerValidation(data) {
      const errors = {};

      // Name validation: Must not be empty or whitespace-only
      if (!data.fullName || data.fullName.trim() === '') {
        errors.fullName = 'Full Name is required and cannot be empty.';
      }

      // Email validation: Server-side Regex checking well-formed format
      const emailRegex = /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/;
      if (!data.email || data.email.trim() === '') {
        errors.email = 'Email address is required.';
      } else if (!emailRegex.test(data.email.trim())) {
        errors.email = 'Please provide a well-formed email address (e.g., user@example.com).';
      }

      // Message validation: Must not be empty or whitespace-only
      if (!data.message || data.message.trim() === '') {
        errors.message = 'Message field cannot be empty.';
      }

      return {
        isValid: Object.keys(errors).length === 0,
        errors: errors
      };
    }

    /**
     * Form Submission Handler
     */
    function handleFormSubmit(event) {
      event.preventDefault();

      // Reset previous error state UI
      clearAllErrors();

      // Collect form data
      const formData = {
        fullName: document.getElementById('fullName').value,
        email: document.getElementById('email').value,
        message: document.getElementById('message').value
      };

      // Show Loading state on button
      setLoadingState(true);

      // Simulate a server network request delay (600ms)
      setTimeout(() => {
        // Run simulated server validation
        const validationResult = simulatedServerValidation(formData);

        setLoadingState(false);

        if (!validationResult.isValid) {
          // Render errors on form
          renderErrors(validationResult.errors);
        } else {
          // Render Success Screen
          showSuccessConfirmation(formData);
        }
      }, 600);
    }

    /**
     * Helper to show validation errors inline and via a global banner
     */
    function renderErrors(errors) {
      const globalError = document.getElementById('global-error');
      globalError.classList.remove('hidden');

      for (const [field, message] of Object.entries(errors)) {
        const inputElem = document.getElementById(field);
        const errorElem = document.getElementById(`${field}-error`);
        const errorTextElem = document.getElementById(`${field}-error-text`);

        if (inputElem && errorElem && errorTextElem) {
          // Highlight border
          inputElem.classList.remove('border-slate-300', 'focus:ring-indigo-500', 'focus:border-indigo-500');
          inputElem.classList.add('border-red-500', 'bg-red-50/30', 'focus:ring-red-500', 'focus:border-red-500');

          // Display error message
          errorTextElem.textContent = message;
          errorElem.classList.remove('hidden');
        }
      }
    }

    /**
     * Clear specific field errors on user input
     */
    function clearFieldError(fieldId) {
      const inputElem = document.getElementById(fieldId);
      const errorElem = document.getElementById(`${fieldId}-error`);

      if (inputElem && errorElem) {
        inputElem.classList.remove('border-red-500', 'bg-red-50/30', 'focus:ring-red-500', 'focus:border-red-500');
        inputElem.classList.add('border-slate-300', 'focus:ring-indigo-500', 'focus:border-indigo-500');
        errorElem.classList.add('hidden');
      }

      // Hide global error if all errors cleared
      const hasErrors = document.querySelectorAll('.text-red-600:not(.hidden)').length > 0;
      if (!hasErrors) {
        document.getElementById('global-error').classList.add('hidden');
      }
    }

    /**
     * Clear all error styles and messages
     */
    function clearAllErrors() {
      document.getElementById('global-error').classList.add('hidden');
      ['fullName', 'email', 'message'].forEach(fieldId => clearFieldError(fieldId));
    }

    /**
     * Controls Loading Spinner State
     */
    function setLoadingState(isLoading) {
      const submitBtn = document.getElementById('submit-btn');
      const btnText = document.getElementById('btn-text');
      const btnSpinner = document.getElementById('btn-spinner');

      submitBtn.disabled = isLoading;
      if (isLoading) {
        btnText.classList.add('hidden');
        btnSpinner.classList.remove('hidden');
        submitBtn.classList.add('opacity-80', 'cursor-not-allowed');
      } else {
        btnText.classList.remove('hidden');
        btnSpinner.classList.add('hidden');
        submitBtn.classList.remove('opacity-80', 'cursor-not-allowed');
      }
    }

    /**
     * Displays the Success / Confirmation Screen
     */
    function showSuccessConfirmation(data) {
      // Hide Contact Form view
      document.getElementById('contact-form-view').classList.add('hidden');

      // Populate summary details
      document.getElementById('summary-name').textContent = data.fullName.trim();
      document.getElementById('summary-email').textContent = data.email.trim();
      document.getElementById('summary-message').textContent = data.message.trim();

      // Display Success view
      const successView = document.getElementById('success-view');
      successView.classList.remove('hidden');
      successView.classList.add('animate-fade-in');
    }

    /**
     * Resets form and returns to initial contact form view
     */
    function resetFormView() {
      // Reset input values
      document.getElementById('contact-form').reset();
      clearAllErrors();

      // Toggle views
      document.getElementById('success-view').classList.add('hidden');
      document.getElementById('contact-form-view').classList.remove('hidden');
    }
  </script>
</body>
</html>
```

## 📝 License

This project is open source and available under the [MIT License](LICENSE).
// Aircraft facts and aviation stories.
// All content is stored locally. No external API requests.


// Normalize ICAO aircraft type codes.
function normalizeFactCode(code) {

  return typeof code === "string"
    ? code.trim().toUpperCase()
    : "";
}


// Find stories associated with an aircraft type.
function storiesFor(stories, code) {

  const type = normalizeFactCode(code);

  if (!type || !Array.isArray(stories)) {

    return [];
  }

  return stories.filter(story =>

    Array.isArray(story?.codes) &&

    story.codes.includes(type)
  );
}


// Validate individual database entries.
function isValidStory(story) {

  if (!story || typeof story !== "object") {

    return false;
  }

  return (

    Array.isArray(story.codes) &&

    story.codes.length > 0 &&

    story.codes.every(code =>
      /^[A-Z0-9]{2,4}$/.test(code)
    ) &&

    ["Confirmed", "Unsolved", "Theory"].includes(story.tag) &&

    ["title", "text", "source", "url"].every(field =>

      typeof story[field] === "string" &&

      story[field].trim().length > 0
    ) &&

    story.url.startsWith("https://")
  );
}


// Initialize the aircraft facts interface.
function initializeFacts() {

  const details = document.getElementById("details");

  const openButton = document.getElementById("story-open");

  const backButton = document.getElementById("story-back");

  const closeButton = document.getElementById("details-close");

  const storyType = document.getElementById("story-type");

  const storyList = document.getElementById("story-list");


  // Avoid interrupting the main application
  // if the facts interface is unavailable.
  if (

    !details ||

    !openButton ||

    !backButton ||

    !closeButton ||

    !storyType ||

    !storyList

  ) {

    return;
  }


  let stories = [];

  let selected = null;

  let selectedKey = null;


  // Open or close the facts view.
  function setOpen(open) {

    details.classList.toggle("story-open", open);

    openButton.setAttribute(
      "aria-expanded",
      String(open)
    );
  }


  // Create a story card using safe text rendering.
  function createStoryCard(story) {

    const article = document.createElement("article");

    const tag = document.createElement("small");

    tag.textContent = story.tag;

    tag.dataset.tag = story.tag.toLowerCase();


    const title = document.createElement("h4");

    title.textContent = story.title;


    const text = document.createElement("p");

    text.textContent = story.text;


    const source = document.createElement("cite");

    source.textContent = `Source: ${story.source}`;


    article.append(tag, title, text, source);

    return article;
  }


  // Update the available stories.
  function renderStories() {

    const found = selected

      ? storiesFor(stories, selected.code)

      : [];


    openButton.hidden = found.length === 0;


    if (!found.length) {

      setOpen(false);

      storyType.textContent = "";

      storyList.replaceChildren();

      return;
    }


    storyType.textContent =
      selected.model || selected.code;


    storyList.replaceChildren(

      ...found.map(createStoryCard)
    );
  }


  // Called by panel.js when aircraft details change.
  window.updateFacts = function (plane, code, model) {

    if (!plane) {

      selected = null;

      selectedKey = null;

      renderStories();

      return;
    }


    const type = normalizeFactCode(code);

    const key = `${plane.icao}|${type}`;


    // Do not reset the facts view during regular
    // telemetry updates for the same aircraft.
    if (key === selectedKey) {

      return;
    }


    selectedKey = key;

    selected = {

      code: type,

      model
    };


    setOpen(false);

    renderStories();
  };


  // Touchscreen controls.
  openButton.addEventListener("click", () => {

    if (!openButton.hidden) {

      setOpen(true);
    }
  });


  backButton.addEventListener("click", () => {

    setOpen(false);
  });


  closeButton.addEventListener("click", () => {

    window.updateFacts(null);
  });


  // Hide the facts interface until data is available.
  renderStories();


  // Load the database once per page load.
  fetch("/static/facts.json")

    .then(response => {

      if (!response.ok) {

        throw new Error(
          `Facts database returned ${response.status}`
        );
      }

      return response.json();
    })

    .then(data => {

      if (!Array.isArray(data)) {

        throw new Error("Invalid facts database.");
      }

      stories = data.filter(isValidStory);

      renderStories();
    })

    .catch(error => {

      console.warn("Aircraft facts unavailable:", error);

      stories = [];

      renderStories();
    });
}


// Initialize in the browser.
if (typeof document !== "undefined") {

  initializeFacts();
}


// Export helpers for automated testing.
if (

  typeof module !== "undefined" &&

  module.exports

) {

  module.exports = {

    normalizeFactCode,

    storiesFor,

    isValidStory
  };
}
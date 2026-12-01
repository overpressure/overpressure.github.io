// SPDX-License-Identifier: Unlicense
// Put the download for this computer first and make the top button download it. Without JavaScript, or on a
// phone or tablet (the app runs on a computer), every system is listed alike and the button jumps to the list.
"use strict";

(function () {
  const ua = navigator.userAgent;
  const platform = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || "";
  // iPads say they are Macs; only their touch points tell them apart.
  const touchMac = /mac/i.test(platform) && navigator.maxTouchPoints > 1;
  let os = null;
  if (/android|iphone|ipad|ipod/i.test(ua) || touchMac) {
    os = null;
  } else if (/win/i.test(platform)) {
    os = "windows";
  } else if (/mac/i.test(platform)) {
    os = "macos";
  } else if (/linux/i.test(platform)) {
    os = "linux";
  }

  const list = document.querySelector(".systems");
  const item = os && list && list.querySelector('[data-os="' + os + '"]:not(.missing)');
  if (!item) {
    return;
  }
  list.prepend(item);
  item.classList.add("this");

  const link = item.querySelector("a.button");
  const get = document.getElementById("get");
  get.href = link.href;
  get.setAttribute("download", "");
  get.querySelector("span").textContent = "Download for " + item.dataset.name;
  // Under the button: the file's size, and the way to the other systems.
  const line = document.getElementById("get-for");
  line.replaceChildren();
  const size = document.createElement("li");
  size.textContent = item.querySelector(".button span").textContent + ", " + item.querySelector(".detail").textContent;
  const others = document.createElement("li");
  const jump = document.createElement("a");
  jump.href = "#download";
  jump.textContent = "Other systems";
  others.append(jump);
  line.append(size, others);
})();

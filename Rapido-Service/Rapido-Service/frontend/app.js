"use strict";
const form = document.getElementById("ride-form");
const estimate = document.getElementById("estimate");
const details = document.getElementById("details");
const status = document.getElementById("status");
const book = document.getElementById("book");
const quote = document.getElementById("quote");
let quotedRide = null;
let revision = 0;
let busy = false;
function payload() {
  const data = Object.fromEntries(new FormData(form));
  data.distance = Number(data.distance);
  return data;
}
async function request(path, data) {
  const response = await fetch(path, {method:"POST", headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Request failed");
  return result;
}
function setBusy(value) { busy=value; quote.disabled=value; book.disabled=value||!quotedRide; }
form.addEventListener("input", () => {
  revision++; quotedRide=null; book.disabled=true; estimate.textContent="—";
  details.textContent="Route changed. Generate a new estimate."; status.textContent="";
});
form.addEventListener("submit", async event => {
  event.preventDefault(); if(busy)return; const current=revision; const ride=payload();
  quotedRide=null;setBusy(true);status.textContent="Calculating…";
  try {
    const result=await request("/api/quote",ride);
    if(current!==revision)return;
    quotedRide=ride;estimate.textContent="₹"+result.fare;
    details.textContent=result.ride_type+" • "+result.distance+" km • simulated fare";
    status.textContent="Estimate ready.";
  } catch(error){if(current===revision)status.textContent=error.message;}
  finally {setBusy(false);}
});
book.addEventListener("click",async()=>{
  if(!quotedRide||busy)return;const ride=quotedRide;const current=revision;setBusy(true);status.textContent="Submitting demo booking…";
  try {
    const result=await request("/api/bookings",ride);
    if(current!==revision)return;
    status.textContent="Demo confirmed: "+result.booking_id+" • ₹"+result.fare;
    quotedRide=null;
  }catch(error){if(current===revision)status.textContent=error.message;}
  finally{setBusy(false);}
});

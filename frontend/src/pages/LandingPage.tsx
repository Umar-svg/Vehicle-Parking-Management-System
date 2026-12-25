import { Link } from "react-router-dom";
import "./landing.css";

const steps = [
  ["Add your vehicle", "Register as a driver and save your car or motorcycle using its plate number."],
  ["Choose a space", "Search by area, compare hourly rates and reserve an available space that fits your vehicle."],
  ["Check in", "Show your booking reference to the attendant before the hold expires. Settle the parking fee when you leave."]
];

const questions = [
  ["Can I book for later?", "Reservations hold a space for immediate arrival. Check the expiry time in My Bookings before you leave."],
  ["What if I change my plans?", "Open My Bookings and cancel your active reservation before check-in to release the space."],
  ["Where can I see my parking fees?", "Each area shows its hourly rate before you reserve. After checkout, open History to review your parking session and fee."]
];

function Brand() {
  return <a className="lp-brand" href="#top"><span aria-hidden="true">P</span>VPMS</a>;
}

export function LandingPage({ dashboard }: { dashboard?: string }) {
  return <div className="lp" id="top">
    <header className="lp-wrap lp-bar">
      <Brand />
      <nav aria-label="Parking guide">
        <a href="#guide">How it works</a>
        <a href="#questions">FAQs</a>
      </nav>
      <Link className="lp-login" to={dashboard || "/login"}>{dashboard ? "My dashboard" : "Sign in"}</Link>
    </header>
    <main>
      <section className="lp-hero">
        <div className="lp-wrap">
          <h1>Find a space.<br/><span>Park with ease.</span></h1>
          <p>Compare hourly rates and reserve a spot for your car or motorcycle before you arrive.</p>
          <div className="lp-actions">
            <Link className="lp-action" to={dashboard || "/login"}>
              {dashboard && dashboard !== "/driver" ? "Open dashboard" : "Find parking"}
              <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><path d="M3 12h17m-7-7 7 7-7 7"/></svg>
            </Link>
            {!dashboard && <Link to="/login?mode=register">Create account</Link>}
          </div>
        </div>
      </section>
      <section className="lp-wrap lp-guide" id="guide">
        <h2>How it works</h2>
        <ol>{steps.map(([heading, body], i) => <li key={heading}>
          <span aria-hidden="true">0{i+1}</span>
          <h3>{heading}</h3><p>{body}</p>
        </li>)}</ol>
      </section>
      <section id="questions" className="lp-faq">
        <div className="lp-wrap">
          <h2>Parking FAQs</h2>
          <div>{questions.map(([q,a]) => <details key={q}><summary>{q}</summary><p>{a}</p></details>)}</div>
        </div>
      </section>
    </main>
    <footer className="lp-wrap lp-bar"><Brand/><a href="#top">Back to top ↑</a></footer>
  </div>;
}

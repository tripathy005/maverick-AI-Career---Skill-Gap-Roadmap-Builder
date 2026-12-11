import Footer from '../components/common/Footer.jsx'
import Navbar from '../components/common/Navbar.jsx'
import {
  BenefitsSection,
  CTASection,
  FeaturesSection,
  HeroSection,
  HowItWorksSection,
} from '../components/landing/LandingSections.jsx'

export default function Home() {
  return (
    <>
      <Navbar />
      <main>
        <HeroSection />
        <FeaturesSection />
        <HowItWorksSection />
        <BenefitsSection />
        <CTASection />
      </main>
      <Footer />
    </>
  )
}

from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from reportlab.lib.enums import TA_CENTER, TA_LEFT
import os

def create_gem_pdf():
    # Create PDF
    filename = "GEM_Tender_Intelligence_Platform.pdf"
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        rightMargin=72,
        leftMargin=72,
        topMargin=72,
        bottomMargin=72
    )
    
    story = []
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        spaceAfter=30,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#1a237e')
    )
    
    subtitle_style = ParagraphStyle(
        'CustomSubtitle',
        parent=styles['Heading2'],
        fontSize=16,
        spaceAfter=20,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#283593')
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=14,
        spaceAfter=12,
        spaceBefore=20,
        textColor=colors.HexColor('#3949ab')
    )
    
    body_style = ParagraphStyle(
        'CustomBody',
        parent=styles['Normal'],
        fontSize=10,
        spaceAfter=6,
        alignment=TA_LEFT
    )
    
    # PAGE 1
    # Title
    story.append(Paragraph("GEM TENDER INTELLIGENCE PLATFORM", title_style))
    story.append(Paragraph("AI-Powered Government Procurement Solution", subtitle_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Executive Summary
    story.append(Paragraph("Executive Summary", heading_style))
    story.append(Paragraph(
        "The GEM Tender Intelligence Platform revolutionizes how businesses interact with the "
        "Government e-Marketplace (GEM) by transforming manual, fragmented bidding processes "
        "into a streamlined, intelligent workflow. Our solution combines automated tender discovery, "
        "AI-powered analysis, and collaborative workspaces to significantly increase bid success "
        "rates while reducing administrative overhead by up to 90%.", 
        body_style
    ))
    story.append(Spacer(1, 0.1*inch))
    
    # Core Components
    story.append(Paragraph("Core Solution Components", heading_style))
    
    components = [
        ["<b>1. Smart Tender Dashboard</b>", 
         "• Automated Keyword Matching<br/>"
         "• In-Platform PDF Preview<br/>"
         "• Real-time Notifications<br/>"
         "• Role-Based Views"],
        
        ["<b>2. AI Intelligence Layer</b>", 
         "• Tender Chat Assistant<br/>"
         "• RFP Generator<br/>"
         "• Context Preservation<br/>"
         "• Compliance Checker"],
        
        ["<b>3. Collaborative Workspace</b>", 
         "• Persistent Bid Environments<br/>"
         "• Team Collaboration<br/>"
         "• Version Control<br/>"
         "• Knowledge Repository"],
        
        ["<b>4. Administrative Control Center</b>", 
         "• User & Permission Management<br/>"
         "• System Analytics<br/>"
         "• Keyword Optimization<br/>"
         "• Compliance Monitoring"]
    ]
    
    comp_table = Table(components, colWidths=[2*inch, 3.5*inch])
    comp_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e8eaf6')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(comp_table)
    
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph("Page 1 of 2", ParagraphStyle('Page', parent=styles['Normal'], fontSize=8, alignment=TA_CENTER)))
    
    # Page Break
    story.append(Spacer(1, inch))
    
    # PAGE 2
    story.append(Paragraph("Quantifiable Benefits & ROI", title_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Efficiency Gains Table
    story.append(Paragraph("Operational Efficiency Gains", heading_style))
    
    efficiency_data = [
        ["<b>Metric</b>", "<b>Improvement</b>", "<b>Impact</b>"],
        ["Manual Monitoring Time", "90% Reduction", "15-20 hours saved/week per user"],
        ["RFP Drafting Time", "70% Faster", "Days → Hours turnaround"],
        ["Tender Response Speed", "3-5x Faster", "Critical competitive advantage"],
        ["Missed Opportunity Rate", "Near 0%", "Comprehensive keyword coverage"]
    ]
    
    eff_table = Table(efficiency_data, colWidths=[1.8*inch, 1.5*inch, 2.7*inch])
    eff_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#5c6bc0')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f5f5f5')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(eff_table)
    
    # Business Impact
    story.append(Paragraph("Business Impact Metrics", heading_style))
    story.append(Paragraph(
        "<b>Increased Win Rates:</b><br/>"
        "• 15-25% improvement in bid success rates<br/>"
        "• Higher quality proposals through AI-assisted compliance checking<br/>"
        "• Better pricing strategies using historical data analysis<br/>"
        "• Stronger value propositions with contextual AI insights<br/><br/>"
        
        "<b>Scalable Operations:</b><br/>"
        "• Handle 3x more bids with same team size<br/>"
        "• Reduce new hire ramp-up from months to weeks<br/>"
        "• Expand to new sectors with minimal incremental cost<br/>"
        "• Standardize processes across multiple locations", 
        body_style
    ))
    
    # Implementation
    story.append(Paragraph("Implementation Strategy", heading_style))
    story.append(Paragraph(
        "<b>Phased Rollout:</b><br/>"
        "1. <b>Foundation (4 weeks):</b> Core dashboard & tender matching<br/>"
        "2. <b>Integration (3 weeks):</b> PDF preview & basic AI features<br/>"
        "3. <b>Optimization (3 weeks):</b> Advanced AI & collaboration tools<br/>"
        "4. <b>Scale (2 weeks):</b> Admin controls & analytics<br/><br/>"
        
        "<b>Success Measurement:</b><br/>"
        "• Week 1-4: User adoption & tender matching accuracy<br/>"
        "• Month 2: Time savings metrics & bid volume increase<br/>"
        "• Month 3: Quality improvements & win rate impact<br/>"
        "• Month 6: Full ROI realization & strategic insights", 
        body_style
    ))
    
    story.append(Spacer(1, 0.3*inch))
    
    # Footer
    footer_text = """
    <b>Ready to transform your GEM bidding process?</b><br/>
    <b>Contact us for a personalized demo and ROI assessment.</b><br/><br/>
    
    <b>Contact Information:</b><br/>
    Email: info@tenderintelligence.com | Phone: +91-XXXXXXXXXX<br/>
    Website: www.tenderintelligence.com
    """
    
    story.append(Paragraph(footer_text, ParagraphStyle(
        'Footer',
        parent=styles['Normal'],
        fontSize=10,
        alignment=TA_CENTER,
        spaceBefore=20
    )))
    
    story.append(Paragraph("Page 2 of 2", ParagraphStyle('Page', parent=styles['Normal'], fontSize=8, alignment=TA_CENTER)))
    
    # Build PDF
    doc.build(story)
    print(f"✅ PDF created successfully: {filename}")
    print(f"📁 Location: {os.path.abspath(filename)}")
    
    return filename

# Create the PDF
if __name__ == "__main__":
    create_gem_pdf()
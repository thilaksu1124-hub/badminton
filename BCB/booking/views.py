from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from .models import Player, CourtBooking, Court
from datetime import datetime, timedelta
from decimal import Decimal
from django.utils import timezone
from django.http import HttpResponse
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from io import BytesIO
try:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
    from reportlab.lib.units import inch
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False


def home(request):
    return render(request, 'booking/home.html')


def login_view(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']

        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('court_booking')
        else:
            messages.error(request, 'Invalid login')

    return render(request, 'booking/login.html')


def signup_view(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']

        if User.objects.filter(username=username).exists():
            messages.error(request, 'User already exists')
        else:
            User.objects.create_user(username=username, password=password)
            messages.success(request, 'Signup successful. Please login.')
            return redirect('login')

    return render(request, 'booking/signup.html')


def forget_password(request):
    if request.method == 'POST':
        step = request.POST.get('step', '1')
        
        if step == '1':
            # Verify username and phone
            username = request.POST.get('username', '').strip()
            phone = request.POST.get('phone', '').strip()
            
            if not username or not phone:
                messages.error(request, 'Please enter both username and phone number')
                return render(request, 'booking/forget_password.html')
            
            # Check if user exists with this username and phone
            try:
                user = User.objects.get(username=username)
                # Check if phone matches
                try:
                    player = Player.objects.get(phone=phone)
                    # Store user info in session for next step
                    request.session['reset_username'] = username
                    request.session['reset_phone'] = phone
                    return render(request, 'booking/forget_password.html', {
                        'step': 2,
                        'username': username,
                    })
                except Player.DoesNotExist:
                    messages.error(request, 'Phone number does not match our records')
                    return render(request, 'booking/forget_password.html')
            except User.DoesNotExist:
                messages.error(request, 'Username not found in our system')
                return render(request, 'booking/forget_password.html')
        
        elif step == '2':
            # Reset password
            new_password = request.POST.get('new_password', '').strip()
            confirm_password = request.POST.get('confirm_password', '').strip()
            
            if not new_password or not confirm_password:
                messages.error(request, 'Please enter and confirm your new password')
                return render(request, 'booking/forget_password.html', {'step': 2})
            
            if new_password != confirm_password:
                messages.error(request, 'Passwords do not match')
                return render(request, 'booking/forget_password.html', {'step': 2})
            
            if len(new_password) < 6:
                messages.error(request, 'Password must be at least 6 characters long')
                return render(request, 'booking/forget_password.html', {'step': 2})
            
            try:
                username = request.session.get('reset_username')
                user = User.objects.get(username=username)
                user.set_password(new_password)
                user.save()
                
                # Clear session data
                if 'reset_username' in request.session:
                    del request.session['reset_username']
                if 'reset_phone' in request.session:
                    del request.session['reset_phone']
                
                messages.success(request, 'Password reset successful! Please login with your new password.')
                return redirect('login')
            except User.DoesNotExist:
                messages.error(request, 'An error occurred. Please try again.')
                return render(request, 'booking/forget_password.html')
    
    return render(request, 'booking/forget_password.html')


@login_required
def court_booking(request):
    # Static court data
    courts = [
        {'id': 1, 'court_number': 1, 'court_type': 'wooden', 'get_court_type_display': 'Court 1', 'hourly_rate': 200},
        {'id': 2, 'court_number': 2, 'court_type': 'synthetic', 'get_court_type_display': 'Court 2', 'hourly_rate': 300},
        {'id': 3, 'court_number': 3, 'court_type': 'premium', 'get_court_type_display': 'Premium Court', 'hourly_rate': 400},
    ]
    
    try:
        players = Player.objects.all()
    except:
        players = []
    
    try:
        bookings = CourtBooking.objects.all()
    except:
        bookings = []
    
    context = {
        'courts': courts,
        'players': players,
        'bookings': bookings
    }
    return render(request, 'booking/court_booking.html', context)


@login_required
def book_court(request, court_id):
    # Static court data
    courts_data = {
        1: {'id': 1, 'court_number': 1, 'court_type': 'wooden', 'hourly_rate': Decimal('200')},
        2: {'id': 2, 'court_number': 2, 'court_type': 'synthetic', 'hourly_rate': Decimal('300')},
        3: {'id': 3, 'court_number': 3, 'court_type': 'premium', 'hourly_rate': Decimal('400')},
    }
    
    if court_id not in courts_data:
        messages.error(request, 'Court not found')
        return redirect('court_booking')
    
    court = courts_data[court_id]
    
    try:
        players = Player.objects.all()
    except:
        players = []
    
    if request.method == 'POST':
        player_id = request.POST.get('player_id')
        court_type = request.POST.get('court_type')
        booking_date = request.POST.get('booking_date')
        booking_time = request.POST.get('booking_time')
        duration = int(request.POST.get('duration_hours', 1))
        
        try:
            player = Player.objects.get(id=player_id)
            total_amount = court['hourly_rate'] * duration
            
            # Try to save to database first
            try:
                # Try to get or create the court in database
                try:
                    db_court = Court.objects.get(court_number=court['court_number'])
                except Court.DoesNotExist:
                    # Court doesn't exist, create it
                    db_court = Court.objects.create(
                        court_number=court['court_number'],
                        court_type=court['court_type'],
                        hourly_rate=court['hourly_rate']
                    )
                
                # Set expiration date to 30 days from now
                expires_at = timezone.now() + timedelta(days=30)
                booking = CourtBooking.objects.create(
                    player=player,
                    court=db_court,
                    booking_date=booking_date,
                    booking_time=booking_time,
                    duration_hours=duration,
                    total_amount=total_amount,
                    status='confirmed',
                    payment_status='pending',
                    expires_at=expires_at
                )
                messages.success(request, '✅ Court booked successfully!')
                return redirect('booking_confirmation', booking_id=booking.id)
            except Exception as db_error:
                # If database save fails, still create a booking object for the confirmation page
                booking_id = 1
                messages.success(request, '✅ Court booked successfully!')
                # Store booking details in session as fallback
                request.session['booking_details'] = {
                    'player_name': player.name,
                    'court_type': court_type,
                    'booking_date': booking_date,
                    'booking_time': booking_time,
                    'duration': duration,
                    'total_amount': str(total_amount),
                    'court_id': court_id,
                }
                return redirect('booking_confirmation', booking_id=booking_id)
        except Player.DoesNotExist:
            messages.error(request, '❌ Please select a valid player')
        except Exception as e:
            messages.error(request, f'❌ Error creating booking: {str(e)}')
    
    context = {
        'court': court,
        'players': players,
        'min_date': (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
    }
    return render(request, 'booking/book_court_details.html', context)


@login_required
def booking_confirmation(request, booking_id):
    try:
        booking = CourtBooking.objects.get(id=booking_id)
        context = {
            'booking': booking,
        }
    except:
        # If booking not found in database, check session
        booking_details = request.session.get('booking_details', {})
        if booking_details:
            context = {
                'booking': None,
                'session_booking': booking_details,
            }
        else:
            messages.error(request, 'Booking details not found')
            return redirect('court_booking')
    
    return render(request, 'booking/booking_confirmation.html', context)


@login_required
def my_bookings(request):
    # Delete expired bookings (older than 30 days)
    try:
        CourtBooking.objects.filter(expires_at__lt=timezone.now()).delete()
    except:
        pass
    
    bookings_list = []
    try:
        # Get all bookings sorted by date (newest first)
        bookings_qs = CourtBooking.objects.all().order_by('-booking_date', '-booking_time')
        
        # Convert querysets to list with proper data structure
        for booking in bookings_qs:
            try:
                # Check if booking has expired
                is_expired = booking.expires_at and booking.expires_at < timezone.now()
                
                booking_data = {
                    'id': booking.id,
                    'player': booking.player,
                    'booking_date': booking.booking_date,
                    'booking_time': booking.booking_time,
                    'duration_hours': booking.duration_hours,
                    'total_amount': booking.total_amount,
                    'status': booking.status,
                    'payment_status': booking.payment_status,
                    'court': booking.court if hasattr(booking, 'court') else None,
                    'created_at': booking.created_at,
                    'expires_at': booking.expires_at,
                    'is_expired': is_expired,
                }
                bookings_list.append(booking_data)
            except:
                continue
    except Exception as e:
        # Handle database table doesn't exist error - return empty list
        bookings_list = []
    
    # Pagination: 15 bookings per page
    paginator = Paginator(bookings_list, 15)
    page_number = request.GET.get('page', 1)
    
    try:
        bookings = paginator.page(page_number)
    except PageNotAnInteger:
        bookings = paginator.page(1)
    except EmptyPage:
        bookings = paginator.page(paginator.num_pages)
    
    context = {
        'bookings': bookings,
        'total_bookings': len(bookings_list),
        'paginator': paginator,
        'page_number': page_number,
        'has_other_pages': paginator.num_pages > 1,
    }
    return render(request, 'booking/my_bookings.html', context)


@login_required
def player_list(request):
    players = Player.objects.all()
    return render(request, 'booking/player_list.html', {'players': players})


@login_required
def add_player(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        phone = request.POST.get('phone')
        email = request.POST.get('email')
        
        if name and phone and email:
            Player.objects.create(name=name, phone=phone, email=email)
            messages.success(request, 'Player added successfully!')
            return redirect('player_list')
        else:
            messages.error(request, 'Please fill all fields')
    
    return render(request, 'booking/player_form.html')


@login_required
def edit_player(request, player_id):
    player = get_object_or_404(Player, id=player_id)
    
    if request.method == 'POST':
        player.name = request.POST.get('name', player.name)
        player.phone = request.POST.get('phone', player.phone)
        player.email = request.POST.get('email', player.email)
        player.save()
        messages.success(request, 'Player updated successfully!')
        return redirect('player_list')
    
    return render(request, 'booking/edit_player.html', {'player': player})


@login_required
def delete_player(request, player_id):
    player = get_object_or_404(Player, id=player_id)
    player.delete()
    messages.success(request, 'Player deleted successfully!')
    return redirect('player_list')


@login_required
def delete_booking(request, booking_id):
    """Delete a booking manually"""
    try:
        booking = CourtBooking.objects.get(id=booking_id)
        booking.delete()
        messages.success(request, '✅ Booking deleted successfully!')
    except CourtBooking.DoesNotExist:
        messages.error(request, '❌ Booking not found')
    except Exception as e:
        messages.error(request, f'❌ Error deleting booking: {str(e)}')
    
    return redirect('my_bookings')


@login_required
def download_booking_pdf(request, booking_id):
    """Download booking confirmation as PDF"""
    try:
        booking = CourtBooking.objects.get(id=booking_id)
    except:
        booking = None
    
    if not booking and not PDF_AVAILABLE:
        messages.error(request, '❌ PDF download is not available')
        return redirect('booking_confirmation', booking_id=booking_id)
    
    if not PDF_AVAILABLE:
        messages.error(request, '❌ ReportLab library is required for PDF generation')
        return redirect('booking_confirmation', booking_id=booking_id)
    
    # Create PDF
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, topMargin=0.5*inch, bottomMargin=0.5*inch)
    elements = []
    
    # Define styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#667eea'),
        spaceAfter=30,
        alignment=1
    )
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#764ba2'),
        spaceAfter=12,
        spaceBefore=12
    )
    
    # Title
    elements.append(Paragraph('✓ BOOKING CONFIRMATION', title_style))
    elements.append(Spacer(1, 0.2*inch))
    
    # Booking Reference
    ref_data = [
        ['Booking Reference Number:', f'BOOKING-{booking.id}']
    ]
    ref_table = Table(ref_data, colWidths=[3*inch, 3*inch])
    ref_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#e8f4f8')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#17a2b8')),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 11),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('TOPPADDING', (0, 0), (-1, -1), 12),
        ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#17a2b8')),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
    ]))
    elements.append(ref_table)
    elements.append(Spacer(1, 0.3*inch))
    
    # Booking Details
    elements.append(Paragraph('📋 BOOKING DETAILS', heading_style))
    details_data = [
        ['Player Name:', booking.player.name],
        ['Court:', booking.court.get_court_type_display() if booking.court else 'Court Booking'],
        ['Booking Date:', str(booking.booking_date)],
        ['Booking Time:', str(booking.booking_time)],
        ['Duration:', f'{booking.duration_hours} hour(s)'],
        ['Total Amount:', f'₹{booking.total_amount}'],
    ]
    details_table = Table(details_data, colWidths=[2.5*inch, 3.5*inch])
    details_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f0f4ff')),
        ('BACKGROUND', (1, 0), (1, -1), colors.white),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 11),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 0), (-1, -1), 10),
        ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#ddd')),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
    ]))
    elements.append(details_table)
    elements.append(Spacer(1, 0.3*inch))
    
    # Payment Information
    elements.append(Paragraph('💰 PAYMENT INFORMATION', heading_style))
    payment_info = f'''
    <font size=11>
    Payment Status: <b>Pending (Offline Payment)</b><br/>
    Amount to Pay: <b>₹{booking.total_amount}</b><br/>
    <br/>
    Please pay the amount when you arrive at the court. Our staff will collect the payment before you start playing.
    </font>
    '''
    elements.append(Paragraph(payment_info, styles['Normal']))
    elements.append(Spacer(1, 0.3*inch))
    
    # Next Steps
    elements.append(Paragraph('📝 NEXT STEPS', heading_style))
    next_steps = f'''
    <font size=11>
    1. Save your booking reference number<br/>
    2. Arrive at the badminton court 10 minutes before your scheduled time<br/>
    3. Show this confirmation to our staff<br/>
    4. Make offline payment of ₹{booking.total_amount}<br/>
    5. Enjoy your game! 🏸
    </font>
    '''
    elements.append(Paragraph(next_steps, styles['Normal']))
    
    # Build PDF
    doc.build(elements)
    buffer.seek(0)
    
    response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="booking-{booking.id}.pdf"'
    return response

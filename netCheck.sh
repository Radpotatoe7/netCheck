#!/bin/bash

sickasslogo="
 _   _     __     ____ _               _    
| \ | | ___| |_  / ___| |__   ___  ___| | __
|  \| |/ _ \ __|| |   | '_ \ / _ \/ __| |/ /
| |\  |  __/ |_ | |___| | | |  __/ (__|   < 
|_| \_|\___|\__| \____|_| |_|\___|\___|_|\_\_
----------------------------------------------------
"

#Sick ass logo
echo "$sickasslogo"

#Site pinging here
echo "Enter site to ping: (default is steampowered.com)"
read site
site=${site:-steampowered.com}

trap 'tput cnorm; echo' EXIT #so that i dont steal your cursor after exiting 
tput civis #hiding your cursor away


#Loop for updating values in intervals
while true; do
    #reading /proc/net/wireless
    read -r link level noise < <(
        awk '/wlan/ {print $3, $4, $5}' /proc/net/wireless
    )
    echo "WiFi Status:"
    echo "Link : $link"
    echo "Level: $level"
    if [ "$noise" = "-256" ];then #my lappy couldnt read , i dont think anyone can
        echo "Noise: Unsupported"
    else
        echo "Noise: $noise"
    fi
    
    echo ""

    #Latency calculation
    ping_time=$(ping -c 1 -W 1 "$site" | awk -F'time=' '/time=/{print $2}')
    if [ -n "$ping_time" ]; then
        echo "Latency: $ping_time"
    else
        echo "Latency: Timeout"
    fi
    echo ""

    #Quit check
    echo "Press q to quit."

    read -t 1 -n 1 key
    if [ "$key" = "q" ]; then
        break
    fi

    #Reprint for value updation.
    printf "\033[8A"
done
#include <arpa/inet.h>   // inet_pton, inet_ntop, htons, ntohs
#include <ifaddrs.h>     // getifaddrs, freeifaddrs
#include <netinet/in.h>  // sockaddr_in
#include <sys/socket.h>  // socket, bind, listen, accept, send, recv
#include <unistd.h>      // close
#include <cstdio>        // perror
#include <iostream>
#include <set>
#include <string>
using namespace std;
const int PORT = 9000;
set<string> apny_ips() {
    set<string> ips;
    ips.insert("127.0.0.1");  
    ifaddrs* list;        
    list = nullptr;
    if (getifaddrs(&list) == -1) {
        perror("getifaddrs");
        return ips;
    }
    for (ifaddrs* i = list; i != nullptr; i = i->ifa_next) {
        if (i->ifa_addr == nullptr){
            continue;
        } 
        if (i->ifa_addr->sa_family != AF_INET){
            continue;
        }    
        sockaddr_in* a = (sockaddr_in*)i->ifa_addr;
        char text[INET_ADDRSTRLEN];
        inet_ntop(AF_INET, &a->sin_addr, text, sizeof text);  // ye 4 bit number ko text me convert krta hai
        ips.insert(text);
    }
    freeifaddrs(list);
    return ips;
}
int main(int argc, char* argv[]) {
    string host;
    if(argc>1){
        host=argv[1];
    }
    else{
        host="127.0.0.1";
    }
    set<string> server_ip = apny_ips();
    // 1. socket()
    int server_fd = socket(AF_INET, SOCK_STREAM, 0);
    if (server_fd < 0) { perror("socket"); return 1; }
    int yes = 1;
    setsockopt(server_fd, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof yes);   // taakey hum us port ko baar baar use kr sky
    // 2. bind()
    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(PORT);
    if (inet_pton(AF_INET, host.c_str(), &addr.sin_addr) != 1) {
        cerr << "Wrong IPv4 address: " << host << "\n";
        return 1;
    }
    if (bind(server_fd, (sockaddr*)&addr, sizeof addr) < 0) {
        perror("bind");
        return 1;
    }
    // 3. listen()
    if (listen(server_fd, 5) < 0) { perror("listen"); return 1; }
    cout << "Server " << host << ":" << PORT << endl;
    // 4. accept() loop
    while (true) {
        sockaddr_in client_ip{};
        socklen_t client_len = sizeof(client_ip);
        int conn_fd = accept(server_fd, (sockaddr*)&client_ip,&client_len ); // jab me simple sizeof likhta to error aata because mei client kei ips store kr raha tha 
        if (conn_fd < 0){ 
            perror("accept");
            continue;
        }
        // Client ka IP aur port
        char ip_text[INET_ADDRSTRLEN];
        inet_ntop(AF_INET, &client_ip.sin_addr, ip_text, sizeof ip_text);
        string c_ip = ip_text;
        int client_port = ntohs(client_ip.sin_port);
        // LOCAL ya REMOTE: client ka IP apni list mein hai ya nahi
        string check;
        if(server_ip.count(c_ip) > 0){
            check="LOCAL";
        }
        else{
            check="REMOTE";
        }
        cout << "Client " << c_ip << ":" << client_port << " -> " << check << "\n";
        sleep(15);
        // Client ka message padho
        char buffer[1024] = {};
        ssize_t n = recv(conn_fd, buffer, sizeof buffer - 1, 0);
        if (n > 0) cout << "Message: " << buffer << "\n";
        // Jawab bhejo
        send(conn_fd, check.c_str(), check.size(), 0);
        close(conn_fd);   // sirf is client ka socket band
    }
}   




//Mei yaha per apny ips waley function ki jagah getsockname wala function bhi use krskta tha lekin wo sirf usi time waley server ip kei sath check krta hai 
// agr client 127 waley ip kei sath server ko wifi waley ip se connect hony ki koshihs kry to wo usko remote show krta 
// hai lekin isko local show krna chahiye ye aik bohat bara flow hai getsockname mei isliye meney set wala function use kiya.